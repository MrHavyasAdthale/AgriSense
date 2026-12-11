// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'AgriSense';

  @override
  String get tabHome => 'Home';

  @override
  String get tabPlots => 'Plots';

  @override
  String get tabScan => 'Scan';

  @override
  String get tabMarket => 'Market';

  @override
  String get tabAlerts => 'Alerts';

  @override
  String get menuProfile => 'Profile';

  @override
  String get menuLanguage => 'Language';

  @override
  String get menuDiary => 'Farm Diary';

  @override
  String get menuSettings => 'Settings';

  @override
  String get menuDemoPanel => 'Demo Control Panel';

  @override
  String get menuAbout => 'About';

  @override
  String get todaysActions => 'Today\'s actions';

  @override
  String get quickScanLeaf => 'Scan Leaf';

  @override
  String get quickAddPlot => 'Add Plot';

  @override
  String get quickViewPrices => 'View Prices';

  @override
  String get simulated => 'Simulated';

  @override
  String get simulatedExplainer =>
      'This data comes from a simulated field robot, not a real sensor.';

  @override
  String plotArea(String acres, String hectares) {
    return '$acres acres ($hectares ha)';
  }

  @override
  String get noCrop => 'No crop';

  @override
  String get soilMoisture => 'Soil moisture';

  @override
  String lastUpdated(String time) {
    return 'Last updated $time';
  }

  @override
  String get loadError => 'Could not reach the AgriSense server.';

  @override
  String get retry => 'Retry';

  @override
  String get noPlots => 'No plots yet.';

  @override
  String get comingSoon => 'Coming in a later phase';

  @override
  String get advisoryDisclaimer =>
      'Advisory. Confirm with your local agriculture officer.';
}
