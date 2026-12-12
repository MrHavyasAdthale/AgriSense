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

  @override
  String offlineBanner(String time) {
    return 'ఆఫ్‌లైన్. $time న సేవ్ చేసిన డేటా చూపిస్తోంది.';
  }

  @override
  String get askFailed => 'సమాధానం రాలేదు. కనెక్షన్ చూసి మళ్ళీ ప్రయత్నించండి.';

  @override
  String get aboutText =>
      'అగ్రిసెన్స్ నేల సెన్సార్లు, వాతావరణం మరియు నమ్మకమైన మూలాల నుండి ప్రతి పొలానికి సలహా ఇస్తుంది. ఈ డెమోలో ఫీల్డ్ రోబోలు సిమ్యులేటెడ్.';

  @override
  String get acknowledge => 'చూశాను';

  @override
  String get acknowledged => 'చూడబడింది';

  @override
  String get airTemp => 'గాలి ఉష్ణోగ్రత';

  @override
  String get allPlots => 'అన్ని పొలాలు';

  @override
  String get applyTo => 'దేనికి వర్తింపజేయాలి';

  @override
  String get askAboutPlot => 'అడగండి';

  @override
  String get askAgriSense => 'అగ్రిసెన్స్‌ను అడగండి';

  @override
  String get askBlocked => 'ఈ ప్రశ్నకు సమాధానం ఇవ్వలేము.';

  @override
  String get askHint =>
      'పంటలు, పురుగులు, నేల లేదా నీటి గురించి అడగండి. సమాధానాలు మూలాలతో వస్తాయి.';

  @override
  String get askNotFound => 'ఈ ప్రశ్నపై ఇంకా నమ్మకమైన మూలం లేదు.';

  @override
  String get askPlaceholder => 'మీ ప్రశ్న టైప్ చేయండి';

  @override
  String batteryValue(String pct) {
    return 'బ్యాటరీ $pct%';
  }

  @override
  String get cancel => 'రద్దు';

  @override
  String get chooseLanguage => 'మీ భాషను ఎంచుకోండి';

  @override
  String dayWater(String etc, String rain) {
    return 'పంట $etc మి.మీ వాడుతుంది, వర్షం $rain మి.మీ';
  }

  @override
  String get days7 => '7 రోజులు';

  @override
  String get demoDisabled => 'ఈ సర్వర్‌లో డెమో నియంత్రణలు ఆఫ్‌లో ఉన్నాయి.';

  @override
  String get demoExplainer =>
      'డెమో కోసం మాత్రమే: ఈ స్విచ్‌లు సిమ్యులేటెడ్ రోబోలు పంపే డేటాను మారుస్తాయి.';

  @override
  String demoOtpHint(String code) {
    return 'డెమో: $code నమోదు చేయండి';
  }

  @override
  String get devices => 'పరికరాలు';

  @override
  String get farmName => 'పొలం పేరు';

  @override
  String get getStarted => 'ప్రారంభించండి';

  @override
  String get hours24 => '24 గం';

  @override
  String get hours48 => '48 గం';

  @override
  String get humidity => 'తేమ (గాలి)';

  @override
  String humidityValue(String pct) {
    return 'తేమ $pct%';
  }

  @override
  String irrigateInDays(int days) {
    String _temp0 = intl.Intl.pluralLogic(
      days,
      locale: localeName,
      other: '$days రోజుల్లో నీరు పెట్టండి',
      one: '1 రోజులో నీరు పెట్టండి',
    );
    return '$_temp0';
  }

  @override
  String get irrigateToday => 'ఈరోజు నీరు పెట్టండి';

  @override
  String irrigationAmount(String mm, String litres) {
    return '$mm మి.మీ నీరు ఇవ్వండి (సుమారు $litres లీటర్లు)';
  }

  @override
  String get labTest => 'నేల ల్యాబ్ పరీక్ష';

  @override
  String get lastAnswerSaved => 'చివరి సమాధానం (ఈ ఫోన్‌లో సేవ్ అయింది)';

  @override
  String get listView => 'జాబితా';

  @override
  String litresValue(String litres) {
    return '$litres లీ';
  }

  @override
  String get loading => 'లోడ్ అవుతోంది…';

  @override
  String get mapView => 'మ్యాప్';

  @override
  String get nextDays => 'రాబోయే రోజులు';

  @override
  String get noLabTest => 'ఇంకా ల్యాబ్ పరీక్ష లేదు. పోషక సలహాకు అవసరం.';

  @override
  String get noOpenAlerts => 'ఓపెన్ అలర్ట్‌లు లేవు. అన్ని పొలాలు బాగున్నాయి.';

  @override
  String get noReadings => 'ఇంకా సెన్సార్ రీడింగ్‌లు లేవు.';

  @override
  String get noValidReading => 'సరైన నేల రీడింగ్ లేదు';

  @override
  String get official => 'అధికారిక';

  @override
  String get onForAllPlots => 'అన్ని పొలాలకు ఆన్';

  @override
  String get organic => 'సేంద్రియ';

  @override
  String get otp => 'ఓటీపీ';

  @override
  String get phoneNumber => 'మొబైల్ నంబర్';

  @override
  String get resetDemo => 'డెమో రీసెట్';

  @override
  String get robotsRunning => 'రోబోలు నడుస్తున్నాయి';

  @override
  String get robotsStopped => 'రోబోలు ఆగాయి';

  @override
  String get save => 'సేవ్';

  @override
  String get scDrySpell => 'పొడి వాతావరణం';

  @override
  String get scHeatWave => 'వడగాలి';

  @override
  String get scHeavyRain => 'భారీ వర్షం రాబోతోంది';

  @override
  String get scHighHumidity => 'అధిక తేమ';

  @override
  String get scPestSpotted => 'పురుగు కనిపించింది';

  @override
  String get scRobotOffline => 'రోబో ఆఫ్‌లైన్';

  @override
  String get scSensorFault => 'సెన్సార్ లోపం';

  @override
  String get scenarios => 'సందర్భాలు';

  @override
  String get seasons => 'సీజన్లు';

  @override
  String get seeAll => 'అన్నీ చూడండి';

  @override
  String get send => 'పంపండి';

  @override
  String get sendOtp => 'ఓటీపీ పంపండి';

  @override
  String get serverAddress => 'సర్వర్ చిరునామా';

  @override
  String get serverHelp => 'ఉదాహరణ: http://192.168.1.20:8000';

  @override
  String get simulatedRain =>
      'డెమో కంట్రోల్ ప్యానెల్ భారీ వర్షాన్ని జోడించింది.';

  @override
  String get skipIrrigation => 'నీరు పెట్టవద్దు';

  @override
  String get soilAndWater => 'నేల మరియు నీటి వనరు';

  @override
  String get soilTemp => 'నేల ఉష్ణోగ్రత';

  @override
  String get sources => 'మూలాలు';

  @override
  String sownOn(String date) {
    return 'విత్తినది $date';
  }

  @override
  String stageValue(String stage, String day) {
    return 'దశ: $stage, రోజు $day';
  }

  @override
  String get tabAdvice => 'సలహా';

  @override
  String get tabCrops => 'పంటలు';

  @override
  String get tabHistory => 'చరిత్ర';

  @override
  String get tabLive => 'లైవ్';

  @override
  String get theme => 'థీమ్';

  @override
  String get themeDark => 'డార్క్';

  @override
  String get themeLight => 'లైట్';

  @override
  String get themeSystem => 'ఫోన్ లాగా';

  @override
  String get topAlerts => 'అలర్ట్‌లు';

  @override
  String get trigger => 'పంపండి';

  @override
  String get weatherSource => 'వాతావరణం: Open-Meteo';

  @override
  String get weatherUnavailable => 'వాతావరణం ఇప్పుడు అందుబాటులో లేదు.';

  @override
  String get welcomeTagline => 'ప్రతి పొలానికి తెలివైన సలహా';

  @override
  String get why => 'ఎందుకు?';

  @override
  String windValue(String kmh) {
    return 'గాలి $kmh కి.మీ/గం';
  }

  @override
  String get wrongOtp => 'తప్పు ఓటీపీ';

  @override
  String get wxClear => 'నిర్మలం';

  @override
  String get wxCloudy => 'మేఘావృతం';

  @override
  String get wxFog => 'పొగమంచు';

  @override
  String get wxRain => 'వర్షం';

  @override
  String get wxStorm => 'ఉరుములతో వర్షం';

  @override
  String get yourName => 'మీ పేరు';
}
