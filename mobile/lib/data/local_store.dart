import 'package:hive_ce_flutter/hive_ce_flutter.dart';

/// Small key-value store used for settings and the offline API cache.
abstract class KeyValueStore {
  String? get(String key);
  Future<void> put(String key, String value);
}

/// In-memory store for tests.
class MemoryStore implements KeyValueStore {
  final _data = <String, String>{};
  @override
  String? get(String key) => _data[key];
  @override
  Future<void> put(String key, String value) async => _data[key] = value;
}

/// Hive box on the phone; survives app restarts and airplane mode.
class HiveStore implements KeyValueStore {
  HiveStore._(this._box);
  final Box<String> _box;

  static Future<HiveStore> open(String name) async => HiveStore._(await Hive.openBox<String>(name));

  @override
  String? get(String key) => _box.get(key);
  @override
  Future<void> put(String key, String value) => _box.put(key, value);
}

class LocalStores {
  LocalStores({required this.settings, required this.cache});
  final KeyValueStore settings;
  final KeyValueStore cache;

  static Future<LocalStores> openHive() async {
    await Hive.initFlutter();
    return LocalStores(settings: await HiveStore.open('settings'), cache: await HiveStore.open('api_cache'));
  }

  factory LocalStores.memory() => LocalStores(settings: MemoryStore(), cache: MemoryStore());
}
