import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show GlobalMaterialLocalizations;
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_hi.dart';
import 'app_localizations_te.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('hi'),
    Locale('te'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'AgriSense'**
  String get appTitle;

  /// No description provided for @tabHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get tabHome;

  /// No description provided for @tabPlots.
  ///
  /// In en, this message translates to:
  /// **'Plots'**
  String get tabPlots;

  /// No description provided for @tabScan.
  ///
  /// In en, this message translates to:
  /// **'Scan'**
  String get tabScan;

  /// No description provided for @tabMarket.
  ///
  /// In en, this message translates to:
  /// **'Market'**
  String get tabMarket;

  /// No description provided for @tabAlerts.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get tabAlerts;

  /// No description provided for @menuProfile.
  ///
  /// In en, this message translates to:
  /// **'Profile'**
  String get menuProfile;

  /// No description provided for @menuLanguage.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get menuLanguage;

  /// No description provided for @menuDiary.
  ///
  /// In en, this message translates to:
  /// **'Farm Diary'**
  String get menuDiary;

  /// No description provided for @menuSettings.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get menuSettings;

  /// No description provided for @menuDemoPanel.
  ///
  /// In en, this message translates to:
  /// **'Demo Control Panel'**
  String get menuDemoPanel;

  /// No description provided for @menuAbout.
  ///
  /// In en, this message translates to:
  /// **'About'**
  String get menuAbout;

  /// No description provided for @todaysActions.
  ///
  /// In en, this message translates to:
  /// **'Today\'s actions'**
  String get todaysActions;

  /// No description provided for @quickScanLeaf.
  ///
  /// In en, this message translates to:
  /// **'Scan Leaf'**
  String get quickScanLeaf;

  /// No description provided for @quickAddPlot.
  ///
  /// In en, this message translates to:
  /// **'Add Plot'**
  String get quickAddPlot;

  /// No description provided for @quickViewPrices.
  ///
  /// In en, this message translates to:
  /// **'View Prices'**
  String get quickViewPrices;

  /// No description provided for @simulated.
  ///
  /// In en, this message translates to:
  /// **'Simulated'**
  String get simulated;

  /// No description provided for @simulatedExplainer.
  ///
  /// In en, this message translates to:
  /// **'This data comes from a simulated field robot, not a real sensor.'**
  String get simulatedExplainer;

  /// No description provided for @plotArea.
  ///
  /// In en, this message translates to:
  /// **'{acres} acres ({hectares} ha)'**
  String plotArea(String acres, String hectares);

  /// No description provided for @noCrop.
  ///
  /// In en, this message translates to:
  /// **'No crop'**
  String get noCrop;

  /// No description provided for @soilMoisture.
  ///
  /// In en, this message translates to:
  /// **'Soil moisture'**
  String get soilMoisture;

  /// No description provided for @lastUpdated.
  ///
  /// In en, this message translates to:
  /// **'Last updated {time}'**
  String lastUpdated(String time);

  /// No description provided for @loadError.
  ///
  /// In en, this message translates to:
  /// **'Could not reach the AgriSense server.'**
  String get loadError;

  /// No description provided for @retry.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get retry;

  /// No description provided for @noPlots.
  ///
  /// In en, this message translates to:
  /// **'No plots yet.'**
  String get noPlots;

  /// No description provided for @comingSoon.
  ///
  /// In en, this message translates to:
  /// **'Coming in a later phase'**
  String get comingSoon;

  /// No description provided for @advisoryDisclaimer.
  ///
  /// In en, this message translates to:
  /// **'Advisory. Confirm with your local agriculture officer.'**
  String get advisoryDisclaimer;

  /// No description provided for @offlineBanner.
  ///
  /// In en, this message translates to:
  /// **'Offline. Showing data saved {time}.'**
  String offlineBanner(String time);

  /// No description provided for @askFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not get an answer. Check the connection and try again.'**
  String get askFailed;

  /// No description provided for @aboutText.
  ///
  /// In en, this message translates to:
  /// **'AgriSense gives plot-level farm advice from soil sensors, weather and trusted sources. In this demo the field robots are simulated.'**
  String get aboutText;

  /// No description provided for @acknowledge.
  ///
  /// In en, this message translates to:
  /// **'Mark as seen'**
  String get acknowledge;

  /// No description provided for @acknowledged.
  ///
  /// In en, this message translates to:
  /// **'Seen'**
  String get acknowledged;

  /// No description provided for @airTemp.
  ///
  /// In en, this message translates to:
  /// **'Air temperature'**
  String get airTemp;

  /// No description provided for @allPlots.
  ///
  /// In en, this message translates to:
  /// **'All plots'**
  String get allPlots;

  /// No description provided for @applyTo.
  ///
  /// In en, this message translates to:
  /// **'Apply to'**
  String get applyTo;

  /// No description provided for @askAboutPlot.
  ///
  /// In en, this message translates to:
  /// **'Ask'**
  String get askAboutPlot;

  /// No description provided for @askAgriSense.
  ///
  /// In en, this message translates to:
  /// **'Ask AgriSense'**
  String get askAgriSense;

  /// No description provided for @askBlocked.
  ///
  /// In en, this message translates to:
  /// **'This question cannot be answered.'**
  String get askBlocked;

  /// No description provided for @askHint.
  ///
  /// In en, this message translates to:
  /// **'Ask about crops, pests, soil or water. Answers come with their sources.'**
  String get askHint;

  /// No description provided for @askNotFound.
  ///
  /// In en, this message translates to:
  /// **'No trusted source covers this question yet.'**
  String get askNotFound;

  /// No description provided for @askPlaceholder.
  ///
  /// In en, this message translates to:
  /// **'Type your question'**
  String get askPlaceholder;

  /// No description provided for @batteryValue.
  ///
  /// In en, this message translates to:
  /// **'Battery {pct}%'**
  String batteryValue(String pct);

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @chooseLanguage.
  ///
  /// In en, this message translates to:
  /// **'Choose your language'**
  String get chooseLanguage;

  /// No description provided for @dayWater.
  ///
  /// In en, this message translates to:
  /// **'Crop uses {etc} mm, rain {rain} mm'**
  String dayWater(String etc, String rain);

  /// No description provided for @days7.
  ///
  /// In en, this message translates to:
  /// **'7 days'**
  String get days7;

  /// No description provided for @demoDisabled.
  ///
  /// In en, this message translates to:
  /// **'Demo controls are switched off on this server.'**
  String get demoDisabled;

  /// No description provided for @demoExplainer.
  ///
  /// In en, this message translates to:
  /// **'For demos only: these switches change what the simulated robots report.'**
  String get demoExplainer;

  /// No description provided for @demoOtpHint.
  ///
  /// In en, this message translates to:
  /// **'Demo: enter {code}'**
  String demoOtpHint(String code);

  /// No description provided for @devices.
  ///
  /// In en, this message translates to:
  /// **'Devices'**
  String get devices;

  /// No description provided for @farmName.
  ///
  /// In en, this message translates to:
  /// **'Farm name'**
  String get farmName;

  /// No description provided for @getStarted.
  ///
  /// In en, this message translates to:
  /// **'Get started'**
  String get getStarted;

  /// No description provided for @hours24.
  ///
  /// In en, this message translates to:
  /// **'24 h'**
  String get hours24;

  /// No description provided for @hours48.
  ///
  /// In en, this message translates to:
  /// **'48 h'**
  String get hours48;

  /// No description provided for @humidity.
  ///
  /// In en, this message translates to:
  /// **'Humidity'**
  String get humidity;

  /// No description provided for @humidityValue.
  ///
  /// In en, this message translates to:
  /// **'Humidity {pct}%'**
  String humidityValue(String pct);

  /// No description provided for @irrigateInDays.
  ///
  /// In en, this message translates to:
  /// **'{days, plural, =1{Irrigate in 1 day} other{Irrigate in {days} days}}'**
  String irrigateInDays(int days);

  /// No description provided for @irrigateToday.
  ///
  /// In en, this message translates to:
  /// **'Irrigate today'**
  String get irrigateToday;

  /// No description provided for @irrigationAmount.
  ///
  /// In en, this message translates to:
  /// **'Apply {mm} mm (about {litres} litres)'**
  String irrigationAmount(String mm, String litres);

  /// No description provided for @labTest.
  ///
  /// In en, this message translates to:
  /// **'Soil lab test'**
  String get labTest;

  /// No description provided for @lastAnswerSaved.
  ///
  /// In en, this message translates to:
  /// **'Last answer (saved on this phone)'**
  String get lastAnswerSaved;

  /// No description provided for @listView.
  ///
  /// In en, this message translates to:
  /// **'List'**
  String get listView;

  /// No description provided for @litresValue.
  ///
  /// In en, this message translates to:
  /// **'{litres} L'**
  String litresValue(String litres);

  /// No description provided for @loading.
  ///
  /// In en, this message translates to:
  /// **'Loading…'**
  String get loading;

  /// No description provided for @mapView.
  ///
  /// In en, this message translates to:
  /// **'Map'**
  String get mapView;

  /// No description provided for @nextDays.
  ///
  /// In en, this message translates to:
  /// **'Next days'**
  String get nextDays;

  /// No description provided for @noLabTest.
  ///
  /// In en, this message translates to:
  /// **'No lab test yet. Nutrient advice needs one.'**
  String get noLabTest;

  /// No description provided for @noOpenAlerts.
  ///
  /// In en, this message translates to:
  /// **'No open alerts. All plots look fine.'**
  String get noOpenAlerts;

  /// No description provided for @noReadings.
  ///
  /// In en, this message translates to:
  /// **'No sensor readings yet.'**
  String get noReadings;

  /// No description provided for @noValidReading.
  ///
  /// In en, this message translates to:
  /// **'No valid soil reading'**
  String get noValidReading;

  /// No description provided for @official.
  ///
  /// In en, this message translates to:
  /// **'Official'**
  String get official;

  /// No description provided for @onForAllPlots.
  ///
  /// In en, this message translates to:
  /// **'On for all plots'**
  String get onForAllPlots;

  /// No description provided for @organic.
  ///
  /// In en, this message translates to:
  /// **'Organic'**
  String get organic;

  /// No description provided for @otp.
  ///
  /// In en, this message translates to:
  /// **'OTP'**
  String get otp;

  /// No description provided for @phoneNumber.
  ///
  /// In en, this message translates to:
  /// **'Mobile number'**
  String get phoneNumber;

  /// No description provided for @resetDemo.
  ///
  /// In en, this message translates to:
  /// **'Reset demo'**
  String get resetDemo;

  /// No description provided for @robotsRunning.
  ///
  /// In en, this message translates to:
  /// **'Robots running'**
  String get robotsRunning;

  /// No description provided for @robotsStopped.
  ///
  /// In en, this message translates to:
  /// **'Robots stopped'**
  String get robotsStopped;

  /// No description provided for @save.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get save;

  /// No description provided for @scDrySpell.
  ///
  /// In en, this message translates to:
  /// **'Dry spell'**
  String get scDrySpell;

  /// No description provided for @scHeatWave.
  ///
  /// In en, this message translates to:
  /// **'Heat wave'**
  String get scHeatWave;

  /// No description provided for @scHeavyRain.
  ///
  /// In en, this message translates to:
  /// **'Heavy rain coming'**
  String get scHeavyRain;

  /// No description provided for @scHighHumidity.
  ///
  /// In en, this message translates to:
  /// **'High humidity'**
  String get scHighHumidity;

  /// No description provided for @scPestSpotted.
  ///
  /// In en, this message translates to:
  /// **'Pest spotted'**
  String get scPestSpotted;

  /// No description provided for @scRobotOffline.
  ///
  /// In en, this message translates to:
  /// **'Robot offline'**
  String get scRobotOffline;

  /// No description provided for @scSensorFault.
  ///
  /// In en, this message translates to:
  /// **'Sensor fault'**
  String get scSensorFault;

  /// No description provided for @scenarios.
  ///
  /// In en, this message translates to:
  /// **'Scenarios'**
  String get scenarios;

  /// No description provided for @seasons.
  ///
  /// In en, this message translates to:
  /// **'Seasons'**
  String get seasons;

  /// No description provided for @seeAll.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get seeAll;

  /// No description provided for @send.
  ///
  /// In en, this message translates to:
  /// **'Send'**
  String get send;

  /// No description provided for @sendOtp.
  ///
  /// In en, this message translates to:
  /// **'Send OTP'**
  String get sendOtp;

  /// No description provided for @serverAddress.
  ///
  /// In en, this message translates to:
  /// **'Server address'**
  String get serverAddress;

  /// No description provided for @serverHelp.
  ///
  /// In en, this message translates to:
  /// **'Example: http://192.168.1.20:8000'**
  String get serverHelp;

  /// No description provided for @simulatedRain.
  ///
  /// In en, this message translates to:
  /// **'Heavy rain added by the Demo Control Panel.'**
  String get simulatedRain;

  /// No description provided for @skipIrrigation.
  ///
  /// In en, this message translates to:
  /// **'Skip irrigation'**
  String get skipIrrigation;

  /// No description provided for @soilAndWater.
  ///
  /// In en, this message translates to:
  /// **'Soil and water source'**
  String get soilAndWater;

  /// No description provided for @soilTemp.
  ///
  /// In en, this message translates to:
  /// **'Soil temperature'**
  String get soilTemp;

  /// No description provided for @sources.
  ///
  /// In en, this message translates to:
  /// **'Sources'**
  String get sources;

  /// No description provided for @sownOn.
  ///
  /// In en, this message translates to:
  /// **'Sown {date}'**
  String sownOn(String date);

  /// No description provided for @stageValue.
  ///
  /// In en, this message translates to:
  /// **'Stage: {stage}, day {day}'**
  String stageValue(String stage, String day);

  /// No description provided for @tabAdvice.
  ///
  /// In en, this message translates to:
  /// **'Advice'**
  String get tabAdvice;

  /// No description provided for @tabCrops.
  ///
  /// In en, this message translates to:
  /// **'Crops'**
  String get tabCrops;

  /// No description provided for @tabHistory.
  ///
  /// In en, this message translates to:
  /// **'History'**
  String get tabHistory;

  /// No description provided for @tabLive.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get tabLive;

  /// No description provided for @theme.
  ///
  /// In en, this message translates to:
  /// **'Theme'**
  String get theme;

  /// No description provided for @themeDark.
  ///
  /// In en, this message translates to:
  /// **'Dark'**
  String get themeDark;

  /// No description provided for @themeLight.
  ///
  /// In en, this message translates to:
  /// **'Light'**
  String get themeLight;

  /// No description provided for @themeSystem.
  ///
  /// In en, this message translates to:
  /// **'Phone'**
  String get themeSystem;

  /// No description provided for @topAlerts.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get topAlerts;

  /// No description provided for @trigger.
  ///
  /// In en, this message translates to:
  /// **'Send'**
  String get trigger;

  /// No description provided for @weatherSource.
  ///
  /// In en, this message translates to:
  /// **'Weather: Open-Meteo'**
  String get weatherSource;

  /// No description provided for @weatherUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Weather not available right now.'**
  String get weatherUnavailable;

  /// No description provided for @welcomeTagline.
  ///
  /// In en, this message translates to:
  /// **'Smart advice for every plot'**
  String get welcomeTagline;

  /// No description provided for @why.
  ///
  /// In en, this message translates to:
  /// **'Why?'**
  String get why;

  /// No description provided for @windValue.
  ///
  /// In en, this message translates to:
  /// **'Wind {kmh} km/h'**
  String windValue(String kmh);

  /// No description provided for @wrongOtp.
  ///
  /// In en, this message translates to:
  /// **'Wrong OTP'**
  String get wrongOtp;

  /// No description provided for @wxClear.
  ///
  /// In en, this message translates to:
  /// **'Clear'**
  String get wxClear;

  /// No description provided for @wxCloudy.
  ///
  /// In en, this message translates to:
  /// **'Cloudy'**
  String get wxCloudy;

  /// No description provided for @wxFog.
  ///
  /// In en, this message translates to:
  /// **'Fog'**
  String get wxFog;

  /// No description provided for @wxRain.
  ///
  /// In en, this message translates to:
  /// **'Rain'**
  String get wxRain;

  /// No description provided for @wxStorm.
  ///
  /// In en, this message translates to:
  /// **'Thunderstorm'**
  String get wxStorm;

  /// No description provided for @yourName.
  ///
  /// In en, this message translates to:
  /// **'Your name'**
  String get yourName;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'hi', 'te'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'hi':
      return AppLocalizationsHi();
    case 'te':
      return AppLocalizationsTe();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
