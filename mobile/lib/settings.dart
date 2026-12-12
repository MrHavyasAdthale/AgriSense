import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'config.dart';
import 'data/local_store.dart';

/// Opened in main() (Hive) and overridden with memory stores in tests.
final localStoresProvider = Provider<LocalStores>((ref) => LocalStores.memory());

class AppSettings {
  const AppSettings({
    this.languageCode = 'en',
    this.themeMode = ThemeMode.system,
    this.apiUrl = apiBaseUrl,
    this.onboarded = false,
    this.farmerName = '',
    this.farmName = '',
    this.phone = '',
  });

  final String languageCode;
  final ThemeMode themeMode;
  final String apiUrl;
  final bool onboarded;
  final String farmerName;
  final String farmName;
  final String phone;

  AppSettings copyWith({
    String? languageCode,
    ThemeMode? themeMode,
    String? apiUrl,
    bool? onboarded,
    String? farmerName,
    String? farmName,
    String? phone,
  }) =>
      AppSettings(
        languageCode: languageCode ?? this.languageCode,
        themeMode: themeMode ?? this.themeMode,
        apiUrl: apiUrl ?? this.apiUrl,
        onboarded: onboarded ?? this.onboarded,
        farmerName: farmerName ?? this.farmerName,
        farmName: farmName ?? this.farmName,
        phone: phone ?? this.phone,
      );

  Map<String, dynamic> toJson() => {
        'language': languageCode,
        'theme': themeMode.name,
        'api_url': apiUrl,
        'onboarded': onboarded,
        'farmer_name': farmerName,
        'farm_name': farmName,
        'phone': phone,
      };

  factory AppSettings.fromJson(Map<String, dynamic> j) => AppSettings(
        languageCode: j['language'] as String? ?? 'en',
        themeMode: ThemeMode.values.asNameMap()[j['theme']] ?? ThemeMode.system,
        apiUrl: (j['api_url'] as String?)?.isNotEmpty == true ? j['api_url'] as String : apiBaseUrl,
        onboarded: j['onboarded'] as bool? ?? false,
        farmerName: j['farmer_name'] as String? ?? '',
        farmName: j['farm_name'] as String? ?? '',
        phone: j['phone'] as String? ?? '',
      );
}

class SettingsNotifier extends Notifier<AppSettings> {
  static const _key = 'app_settings';

  KeyValueStore get _store => ref.read(localStoresProvider).settings;

  @override
  AppSettings build() {
    final raw = _store.get(_key);
    return raw == null ? const AppSettings() : AppSettings.fromJson(jsonDecode(raw) as Map<String, dynamic>);
  }

  Future<void> update(AppSettings Function(AppSettings) change) async {
    state = change(state);
    await _store.put(_key, jsonEncode(state.toJson()));
  }
}

final settingsProvider = NotifierProvider<SettingsNotifier, AppSettings>(SettingsNotifier.new);
