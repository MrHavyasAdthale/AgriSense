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
}
