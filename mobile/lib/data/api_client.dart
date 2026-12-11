import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

class ApiException implements Exception {
  ApiException(this.message);
  final String message;
  @override
  String toString() => 'ApiException: $message';
}

class ApiClient {
  ApiClient(this.baseUrl, {http.Client? client}) : _http = client ?? http.Client();

  final String baseUrl;
  final http.Client _http;

  Future<dynamic> _get(String path) async {
    final res = await _http
        .get(Uri.parse('$baseUrl$path'))
        .timeout(const Duration(seconds: 10));
    if (res.statusCode != 200) {
      throw ApiException('GET $path failed (${res.statusCode})');
    }
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  Future<List<Plot>> fetchPlots() async {
    final data = await _get('/api/plots') as List;
    return data.map((e) => Plot.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<SensorReading?> fetchLatestReading(String plotId) async {
    final data = await _get('/api/plots/$plotId/readings/latest');
    return data == null ? null : SensorReading.fromJson(data as Map<String, dynamic>);
  }
}
