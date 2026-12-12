import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'local_store.dart';
import 'models.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});
  final String message;
  final int? statusCode;
  @override
  String toString() => 'ApiException: $message';
}

/// When the app is showing saved data because the server could not be reached.
class OfflineInfo {
  const OfflineInfo(this.savedAt);
  final DateTime savedAt;
}

/// Talks to the AgriSense API. Every successful GET is saved, so Home, plots and the
/// last advice still open in airplane mode (spec: offline cache).
class ApiClient {
  ApiClient(this.baseUrl, {KeyValueStore? cache, http.Client? client})
      : _cache = cache ?? MemoryStore(),
        _http = client ?? http.Client();

  final String baseUrl;
  final KeyValueStore _cache;
  final http.Client _http;

  /// Null while online; set to the age of the saved copy when offline.
  final ValueNotifier<OfflineInfo?> offline = ValueNotifier(null);

  static const _timeout = Duration(seconds: 8);

  /// Raw network GET. Tests override this.
  @protected
  Future<dynamic> fetch(String path) async {
    final res = await _http.get(Uri.parse('$baseUrl$path')).timeout(_timeout);
    if (res.statusCode != 200) {
      throw ApiException('GET $path failed (${res.statusCode})', statusCode: res.statusCode);
    }
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  /// Raw network POST. Tests override this.
  @protected
  Future<dynamic> send(String path, Map<String, dynamic> body, {Duration? timeout}) async {
    final res = await _http
        .post(Uri.parse('$baseUrl$path'),
            headers: {'Content-Type': 'application/json'}, body: jsonEncode(body))
        .timeout(timeout ?? _timeout);
    if (res.statusCode < 200 || res.statusCode >= 300) {
      String detail = '${res.statusCode}';
      try {
        detail = (jsonDecode(utf8.decode(res.bodyBytes)) as Map)['detail'].toString();
      } catch (_) {}
      throw ApiException(detail, statusCode: res.statusCode);
    }
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  /// GET with offline fallback: network first, saved copy if the network fails.
  Future<dynamic> getJson(String path) async {
    try {
      final data = await fetch(path);
      await _cache.put(path, jsonEncode({'saved_at': DateTime.now().toUtc().toIso8601String(), 'data': data}));
      if (offline.value != null) offline.value = null;
      return data;
    } catch (e) {
      if (e is ApiException && e.statusCode != null && e.statusCode! < 500) rethrow;
      final saved = _cache.get(path);
      if (saved == null) rethrow;
      final m = jsonDecode(saved) as Map<String, dynamic>;
      final savedAt = DateTime.parse(m['saved_at'] as String).toLocal();
      final current = offline.value;
      if (current == null || savedAt.isBefore(current.savedAt)) offline.value = OfflineInfo(savedAt);
      return m['data'];
    }
  }

  Future<dynamic> postJson(String path, [Map<String, dynamic> body = const {}, Duration? timeout]) =>
      send(path, body, timeout: timeout);

  // Typed helpers
  Future<List<Plot>> fetchPlots() async {
    final data = await getJson('/api/plots') as List;
    return data.map((e) => Plot.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<SensorReading?> fetchLatestReading(String plotId) async {
    final data = await getJson('/api/plots/$plotId/readings/latest');
    return data == null ? null : SensorReading.fromJson(data as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> weather(String plotId) async =>
      (await getJson('/api/plots/$plotId/weather')) as Map<String, dynamic>;

  Future<Map<String, dynamic>> irrigation(String plotId) async =>
      (await getJson('/api/plots/$plotId/irrigation')) as Map<String, dynamic>;

  Future<Map<String, dynamic>> context(String plotId) async =>
      (await getJson('/api/plots/$plotId/context')) as Map<String, dynamic>;

  Future<Map<String, dynamic>> history(String plotId, int hours) async =>
      (await getJson('/api/plots/$plotId/readings/history?hours=$hours')) as Map<String, dynamic>;

  Future<List<AlertItem>> alerts(String plotId) async {
    final data = await getJson('/api/plots/$plotId/alerts?limit=30') as List;
    return [for (final a in data) AlertItem.fromJson(plotId, a as Map<String, dynamic>)];
  }

  Future<void> ackAlert(String plotId, int alertId) => postJson('/api/plots/$plotId/alerts/$alertId/ack');

  Future<Map<String, dynamic>> demoState() async => (await fetch('/api/demo/state')) as Map<String, dynamic>;

  Future<Map<String, dynamic>> setScenario(String scenario, bool on, String? plotId) async =>
      (await postJson('/api/demo/scenario', {'scenario': scenario, 'on': on, 'plot_id': plotId}))
          as Map<String, dynamic>;

  Future<void> setRobots(bool running) => postJson('/api/demo/robots/${running ? 'start' : 'stop'}');

  Future<void> resetDemo() => postJson('/api/demo/reset');

  Future<Map<String, dynamic>> ask(String question, {String? plotId, String? language}) async {
    final res = await postJson(
      '/api/ask',
      {'question': question, 'plot_id': ?plotId, 'language': ?language},
      const Duration(seconds: 60),
    ) as Map<String, dynamic>;
    // Keep the last answer for airplane mode.
    await _cache.put('last_answer', jsonEncode(res));
    return res;
  }

  Map<String, dynamic>? lastAnswer() {
    final s = _cache.get('last_answer');
    return s == null ? null : jsonDecode(s) as Map<String, dynamic>;
  }
}
