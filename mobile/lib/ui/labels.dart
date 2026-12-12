import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../l10n/gen/app_localizations.dart';

/// Localised label for the F5 irrigation action (the API's label is English only).
String irrigationLabel(AppLocalizations l10n, Map<String, dynamic> adv) {
  return switch (adv['action']) {
    'irrigate_today' => l10n.irrigateToday,
    'irrigate_in_days' => l10n.irrigateInDays((adv['days_until'] as num?)?.toInt() ?? 0),
    'skip' => l10n.skipIrrigation,
    _ => l10n.noValidReading,
  };
}

/// WMO weather codes used by Open-Meteo.
IconData weatherIcon(int? code) => switch (code) {
      null => Icons.cloud_queue,
      0 || 1 => Icons.wb_sunny_outlined,
      2 || 3 => Icons.cloud_outlined,
      45 || 48 => Icons.foggy,
      >= 51 && <= 67 || >= 80 && <= 82 => Icons.water_drop_outlined,
      >= 95 => Icons.thunderstorm_outlined,
      _ => Icons.cloud_queue,
    };

String weatherLabel(AppLocalizations l10n, int? code) => switch (code) {
      null => '',
      0 || 1 => l10n.wxClear,
      2 || 3 => l10n.wxCloudy,
      45 || 48 => l10n.wxFog,
      >= 51 && <= 67 || >= 80 && <= 82 => l10n.wxRain,
      >= 95 => l10n.wxStorm,
      _ => l10n.wxCloudy,
    };

String shortDay(BuildContext context, String isoDate) {
  final d = DateTime.tryParse(isoDate);
  if (d == null) return isoDate;
  return DateFormat('EEE d', Localizations.localeOf(context).languageCode).format(d);
}

String scenarioLabel(AppLocalizations l10n, String key, String fallback) => switch (key) {
      'dry_spell' => l10n.scDrySpell,
      'high_humidity' => l10n.scHighHumidity,
      'heat_wave' => l10n.scHeatWave,
      'sensor_fault' => l10n.scSensorFault,
      'robot_offline' => l10n.scRobotOffline,
      'heavy_rain' => l10n.scHeavyRain,
      'pest_spotted' => l10n.scPestSpotted,
      _ => fallback,
    };
