// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appTitle => 'एग्रीसेंस';

  @override
  String get tabHome => 'होम';

  @override
  String get tabPlots => 'खेत';

  @override
  String get tabScan => 'स्कैन';

  @override
  String get tabMarket => 'बाज़ार';

  @override
  String get tabAlerts => 'चेतावनियाँ';

  @override
  String get menuProfile => 'प्रोफ़ाइल';

  @override
  String get menuLanguage => 'भाषा';

  @override
  String get menuDiary => 'खेती डायरी';

  @override
  String get menuSettings => 'सेटिंग्स';

  @override
  String get menuDemoPanel => 'डेमो कंट्रोल पैनल';

  @override
  String get menuAbout => 'जानकारी';

  @override
  String get todaysActions => 'आज के काम';

  @override
  String get quickScanLeaf => 'पत्ती स्कैन करें';

  @override
  String get quickAddPlot => 'खेत जोड़ें';

  @override
  String get quickViewPrices => 'भाव देखें';

  @override
  String get simulated => 'सिम्युलेटेड';

  @override
  String get simulatedExplainer =>
      'यह डेटा असली सेंसर से नहीं, सिम्युलेटेड रोबोट से आता है।';

  @override
  String plotArea(String acres, String hectares) {
    return '$acres एकड़ ($hectares हे)';
  }

  @override
  String get noCrop => 'कोई फसल नहीं';

  @override
  String get soilMoisture => 'मिट्टी की नमी';

  @override
  String lastUpdated(String time) {
    return 'आखिरी अपडेट $time';
  }

  @override
  String get loadError => 'एग्रीसेंस सर्वर से जुड़ नहीं सके।';

  @override
  String get retry => 'फिर कोशिश करें';

  @override
  String get noPlots => 'अभी कोई खेत नहीं।';

  @override
  String get comingSoon => 'अगले चरण में आएगा';

  @override
  String get advisoryDisclaimer =>
      'केवल सलाह। अपने स्थानीय कृषि अधिकारी से पुष्टि करें।';

  @override
  String offlineBanner(String time) {
    return 'ऑफ़लाइन। $time पर सहेजा गया डेटा दिख रहा है।';
  }

  @override
  String get askFailed =>
      'जवाब नहीं मिला। कनेक्शन जाँचें और फिर से कोशिश करें।';

  @override
  String get aboutText =>
      'एग्रीसेंस मिट्टी सेंसर, मौसम और भरोसेमंद स्रोतों से हर खेत के लिए सलाह देता है। इस डेमो में फ़ील्ड रोबोट सिम्युलेटेड हैं।';

  @override
  String get acknowledge => 'देख लिया';

  @override
  String get acknowledged => 'देखा गया';

  @override
  String get airTemp => 'हवा का तापमान';

  @override
  String get allPlots => 'सभी खेत';

  @override
  String get applyTo => 'किस पर लागू करें';

  @override
  String get askAboutPlot => 'पूछें';

  @override
  String get askAgriSense => 'एग्रीसेंस से पूछें';

  @override
  String get askBlocked => 'इस सवाल का जवाब नहीं दिया जा सकता।';

  @override
  String get askHint =>
      'फसल, कीट, मिट्टी या पानी के बारे में पूछें। जवाब स्रोत के साथ आते हैं।';

  @override
  String get askNotFound => 'इस सवाल पर अभी कोई भरोसेमंद स्रोत नहीं है।';

  @override
  String get askPlaceholder => 'अपना सवाल लिखें';

  @override
  String batteryValue(String pct) {
    return 'बैटरी $pct%';
  }

  @override
  String get cancel => 'रद्द करें';

  @override
  String get chooseLanguage => 'अपनी भाषा चुनें';

  @override
  String dayWater(String etc, String rain) {
    return 'फसल $etc मिमी लेगी, बारिश $rain मिमी';
  }

  @override
  String get days7 => '7 दिन';

  @override
  String get demoDisabled => 'इस सर्वर पर डेमो कंट्रोल बंद हैं।';

  @override
  String get demoExplainer =>
      'सिर्फ़ डेमो के लिए: ये स्विच सिम्युलेटेड रोबोट का डेटा बदलते हैं।';

  @override
  String demoOtpHint(String code) {
    return 'डेमो: $code डालें';
  }

  @override
  String get devices => 'उपकरण';

  @override
  String get farmName => 'खेत/फ़ार्म का नाम';

  @override
  String get getStarted => 'शुरू करें';

  @override
  String get hours24 => '24 घंटे';

  @override
  String get hours48 => '48 घंटे';

  @override
  String get humidity => 'नमी (हवा)';

  @override
  String humidityValue(String pct) {
    return 'नमी $pct%';
  }

  @override
  String irrigateInDays(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: '$days दिन में सिंचाई करें',
      one: '1 दिन में सिंचाई करें',
    );
    return '$_temp0';
  }

  @override
  String get irrigateToday => 'आज सिंचाई करें';

  @override
  String irrigationAmount(String mm, String litres) {
    return '$mm मिमी पानी दें (लगभग $litres लीटर)';
  }

  @override
  String get labTest => 'मिट्टी लैब जाँच';

  @override
  String get lastAnswerSaved => 'पिछला जवाब (इस फ़ोन में सहेजा)';

  @override
  String get listView => 'सूची';

  @override
  String litresValue(String litres) {
    return '$litres लीटर';
  }

  @override
  String get loading => 'लोड हो रहा है…';

  @override
  String get mapView => 'नक्शा';

  @override
  String get nextDays => 'आने वाले दिन';

  @override
  String get noLabTest => 'अभी कोई लैब जाँच नहीं। पोषक सलाह के लिए ज़रूरी है।';

  @override
  String get noOpenAlerts => 'कोई खुला अलर्ट नहीं। सभी खेत ठीक हैं।';

  @override
  String get noReadings => 'अभी कोई सेंसर रीडिंग नहीं।';

  @override
  String get noValidReading => 'मिट्टी की सही रीडिंग नहीं';

  @override
  String get official => 'सरकारी';

  @override
  String get onForAllPlots => 'सभी खेतों पर चालू';

  @override
  String get organic => 'जैविक';

  @override
  String get otp => 'ओटीपी';

  @override
  String get phoneNumber => 'मोबाइल नंबर';

  @override
  String get resetDemo => 'डेमो रीसेट करें';

  @override
  String get robotsRunning => 'रोबोट चल रहे हैं';

  @override
  String get robotsStopped => 'रोबोट रुके हैं';

  @override
  String get save => 'सहेजें';

  @override
  String get scDrySpell => 'सूखा दौर';

  @override
  String get scHeatWave => 'लू';

  @override
  String get scHeavyRain => 'भारी बारिश आने वाली';

  @override
  String get scHighHumidity => 'ज़्यादा नमी';

  @override
  String get scPestSpotted => 'कीट दिखा';

  @override
  String get scRobotOffline => 'रोबोट ऑफ़लाइन';

  @override
  String get scSensorFault => 'सेंसर खराबी';

  @override
  String get scenarios => 'स्थितियाँ';

  @override
  String get seasons => 'मौसम/सीज़न';

  @override
  String get seeAll => 'सब देखें';

  @override
  String get send => 'भेजें';

  @override
  String get sendOtp => 'ओटीपी भेजें';

  @override
  String get serverAddress => 'सर्वर पता';

  @override
  String get serverHelp => 'उदाहरण: http://192.168.1.20:8000';

  @override
  String get simulatedRain => 'डेमो कंट्रोल पैनल ने भारी बारिश जोड़ी है।';

  @override
  String get skipIrrigation => 'सिंचाई न करें';

  @override
  String get soilAndWater => 'मिट्टी और पानी का स्रोत';

  @override
  String get soilTemp => 'मिट्टी का तापमान';

  @override
  String get sources => 'स्रोत';

  @override
  String sownOn(String date) {
    return 'बुवाई $date';
  }

  @override
  String stageValue(String stage, String day) {
    return 'अवस्था: $stage, दिन $day';
  }

  @override
  String get tabAdvice => 'सलाह';

  @override
  String get tabCrops => 'फसलें';

  @override
  String get tabHistory => 'इतिहास';

  @override
  String get tabLive => 'लाइव';

  @override
  String get theme => 'थीम';

  @override
  String get themeDark => 'डार्क';

  @override
  String get themeLight => 'लाइट';

  @override
  String get themeSystem => 'फ़ोन जैसा';

  @override
  String get topAlerts => 'अलर्ट';

  @override
  String get trigger => 'भेजें';

  @override
  String get weatherSource => 'मौसम: Open-Meteo';

  @override
  String get weatherUnavailable => 'मौसम अभी उपलब्ध नहीं।';

  @override
  String get welcomeTagline => 'हर खेत के लिए समझदार सलाह';

  @override
  String get why => 'क्यों?';

  @override
  String windValue(String kmh) {
    return 'हवा $kmh किमी/घं';
  }

  @override
  String get wrongOtp => 'गलत ओटीपी';

  @override
  String get wxClear => 'साफ़';

  @override
  String get wxCloudy => 'बादल';

  @override
  String get wxFog => 'कोहरा';

  @override
  String get wxRain => 'बारिश';

  @override
  String get wxStorm => 'आंधी-तूफ़ान';

  @override
  String get yourName => 'आपका नाम';
}
