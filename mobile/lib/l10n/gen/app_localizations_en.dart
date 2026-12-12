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

  @override
  String offlineBanner(String time) {
    return 'Offline. Showing data saved $time.';
  }

  @override
  String get askFailed =>
      'Could not get an answer. Check the connection and try again.';

  @override
  String get aboutText =>
      'AgriSense gives plot-level farm advice from soil sensors, weather and trusted sources. In this demo the field robots are simulated.';

  @override
  String get acknowledge => 'Mark as seen';

  @override
  String get acknowledged => 'Seen';

  @override
  String get airTemp => 'Air temperature';

  @override
  String get allPlots => 'All plots';

  @override
  String get applyTo => 'Apply to';

  @override
  String get askAboutPlot => 'Ask';

  @override
  String get askAgriSense => 'Ask AgriSense';

  @override
  String get askBlocked => 'This question cannot be answered.';

  @override
  String get askHint =>
      'Ask about crops, pests, soil or water. Answers come with their sources.';

  @override
  String get askNotFound => 'No trusted source covers this question yet.';

  @override
  String get askPlaceholder => 'Type your question';

  @override
  String batteryValue(String pct) {
    return 'Battery $pct%';
  }

  @override
  String get cancel => 'Cancel';

  @override
  String get chooseLanguage => 'Choose your language';

  @override
  String dayWater(String etc, String rain) {
    return 'Crop uses $etc mm, rain $rain mm';
  }

  @override
  String get days7 => '7 days';

  @override
  String get demoDisabled => 'Demo controls are switched off on this server.';

  @override
  String get demoExplainer =>
      'For demos only: these switches change what the simulated robots report.';

  @override
  String demoOtpHint(String code) {
    return 'Demo: enter $code';
  }

  @override
  String get devices => 'Devices';

  @override
  String get farmName => 'Farm name';

  @override
  String get getStarted => 'Get started';

  @override
  String get hours24 => '24 h';

  @override
  String get hours48 => '48 h';

  @override
  String get humidity => 'Humidity';

  @override
  String humidityValue(String pct) {
    return 'Humidity $pct%';
  }

  @override
  String irrigateInDays(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: 'Irrigate in $days days',
      one: 'Irrigate in 1 day',
    );
    return '$_temp0';
  }

  @override
  String get irrigateToday => 'Irrigate today';

  @override
  String irrigationAmount(String mm, String litres) {
    return 'Apply $mm mm (about $litres litres)';
  }

  @override
  String get labTest => 'Soil lab test';

  @override
  String get lastAnswerSaved => 'Last answer (saved on this phone)';

  @override
  String get listView => 'List';

  @override
  String litresValue(String litres) {
    return '$litres L';
  }

  @override
  String get loading => 'Loading…';

  @override
  String get mapView => 'Map';

  @override
  String get nextDays => 'Next days';

  @override
  String get noLabTest => 'No lab test yet. Nutrient advice needs one.';

  @override
  String get noOpenAlerts => 'No open alerts. All plots look fine.';

  @override
  String get noReadings => 'No sensor readings yet.';

  @override
  String get noValidReading => 'No valid soil reading';

  @override
  String get official => 'Official';

  @override
  String get onForAllPlots => 'On for all plots';

  @override
  String get organic => 'Organic';

  @override
  String get otp => 'OTP';

  @override
  String get phoneNumber => 'Mobile number';

  @override
  String get resetDemo => 'Reset demo';

  @override
  String get robotsRunning => 'Robots running';

  @override
  String get robotsStopped => 'Robots stopped';

  @override
  String get save => 'Save';

  @override
  String get scDrySpell => 'Dry spell';

  @override
  String get scHeatWave => 'Heat wave';

  @override
  String get scHeavyRain => 'Heavy rain coming';

  @override
  String get scHighHumidity => 'High humidity';

  @override
  String get scPestSpotted => 'Pest spotted';

  @override
  String get scRobotOffline => 'Robot offline';

  @override
  String get scSensorFault => 'Sensor fault';

  @override
  String get scenarios => 'Scenarios';

  @override
  String get seasons => 'Seasons';

  @override
  String get seeAll => 'See all';

  @override
  String get send => 'Send';

  @override
  String get sendOtp => 'Send OTP';

  @override
  String get serverAddress => 'Server address';

  @override
  String get serverHelp => 'Example: http://192.168.1.20:8000';

  @override
  String get simulatedRain => 'Heavy rain added by the Demo Control Panel.';

  @override
  String get skipIrrigation => 'Skip irrigation';

  @override
  String get soilAndWater => 'Soil and water source';

  @override
  String get soilTemp => 'Soil temperature';

  @override
  String get sources => 'Sources';

  @override
  String sownOn(String date) {
    return 'Sown $date';
  }

  @override
  String stageValue(String stage, String day) {
    return 'Stage: $stage, day $day';
  }

  @override
  String get tabAdvice => 'Advice';

  @override
  String get tabCrops => 'Crops';

  @override
  String get tabHistory => 'History';

  @override
  String get tabLive => 'Live';

  @override
  String get theme => 'Theme';

  @override
  String get themeDark => 'Dark';

  @override
  String get themeLight => 'Light';

  @override
  String get themeSystem => 'Phone';

  @override
  String get topAlerts => 'Alerts';

  @override
  String get trigger => 'Send';

  @override
  String get weatherSource => 'Weather: Open-Meteo';

  @override
  String get weatherUnavailable => 'Weather not available right now.';

  @override
  String get welcomeTagline => 'Smart advice for every plot';

  @override
  String get why => 'Why?';

  @override
  String windValue(String kmh) {
    return 'Wind $kmh km/h';
  }

  @override
  String get wrongOtp => 'Wrong OTP';

  @override
  String get wxClear => 'Clear';

  @override
  String get wxCloudy => 'Cloudy';

  @override
  String get wxFog => 'Fog';

  @override
  String get wxRain => 'Rain';

  @override
  String get wxStorm => 'Thunderstorm';

  @override
  String get yourName => 'Your name';
}
