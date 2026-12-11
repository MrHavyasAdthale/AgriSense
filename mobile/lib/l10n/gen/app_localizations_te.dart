// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Telugu (`te`).
class AppLocalizationsTe extends AppLocalizations {
  AppLocalizationsTe([String locale = 'te']) : super(locale);

  @override
  String get appTitle => 'అగ్రిసెన్స్';

  @override
  String get tabHome => 'హోమ్';

  @override
  String get tabPlots => 'పొలాలు';

  @override
  String get tabScan => 'స్కాన్';

  @override
  String get tabMarket => 'మార్కెట్';

  @override
  String get tabAlerts => 'హెచ్చరికలు';

  @override
  String get menuProfile => 'ప్రొఫైల్';

  @override
  String get menuLanguage => 'భాష';

  @override
  String get menuDiary => 'వ్యవసాయ డైరీ';

  @override
  String get menuSettings => 'సెట్టింగ్‌లు';

  @override
  String get menuDemoPanel => 'డెమో కంట్రోల్ ప్యానెల్';

  @override
  String get menuAbout => 'గురించి';

  @override
  String get todaysActions => 'ఈరోజు చేయవలసినవి';

  @override
  String get quickScanLeaf => 'ఆకు స్కాన్';

  @override
  String get quickAddPlot => 'పొలం జోడించు';

  @override
  String get quickViewPrices => 'ధరలు చూడండి';

  @override
  String get simulated => 'సిమ్యులేటెడ్';

  @override
  String get simulatedExplainer =>
      'ఈ డేటా నిజమైన సెన్సార్ నుండి కాదు, సిమ్యులేటెడ్ రోబోట్ నుండి వస్తుంది.';

  @override
  String plotArea(String acres, String hectares) {
    return '$acres ఎకరాలు ($hectares హె)';
  }

  @override
  String get noCrop => 'పంట లేదు';

  @override
  String get soilMoisture => 'నేల తేమ';

  @override
  String lastUpdated(String time) {
    return 'చివరి అప్‌డేట్ $time';
  }

  @override
  String get loadError => 'అగ్రిసెన్స్ సర్వర్‌ను చేరుకోలేకపోయాం.';

  @override
  String get retry => 'మళ్ళీ ప్రయత్నించండి';

  @override
  String get noPlots => 'ఇంకా పొలాలు లేవు.';

  @override
  String get comingSoon => 'తదుపరి దశలో వస్తుంది';

  @override
  String get advisoryDisclaimer =>
      'సలహా మాత్రమే. మీ స్థానిక వ్యవసాయ అధికారితో నిర్ధారించుకోండి.';
}
