import 'dart:convert';

import 'package:agrisense/app.dart';
import 'package:agrisense/data/api_client.dart';
import 'package:agrisense/data/local_store.dart';
import 'package:agrisense/l10n/gen/app_localizations.dart';
import 'package:agrisense/providers.dart';
import 'package:agrisense/settings.dart';
import 'package:agrisense/ui/screens/ask_screen.dart';
import 'package:agrisense/ui/screens/demo_panel_screen.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

final plotJson = {
  'id': 'PLOT-001',
  'farm_id': 'FARM-001',
  'name': 'North Field',
  'area_acres': 2.6,
  'area_hectares': 1.05,
  'color': '#E53935',
  'centroid': {'lat': 16.5066, 'lon': 80.6476},
  'boundary': {
    'type': 'Polygon',
    'coordinates': [
      [
        [80.6470, 16.5070],
        [80.6482, 16.5070],
        [80.6482, 16.5062],
        [80.6470, 16.5070],
      ]
    ],
  },
  'current_crop': 'Tomato',
};

final responses = <String, dynamic>{
  '/api/plots': [plotJson],
  '/api/plots/PLOT-001/readings/latest': {
    'timestamp': '2026-12-11T10:00:00Z',
    'simulated': true,
    'soil_moisture': 32.4,
  },
  '/api/plots/PLOT-001/weather': {
    'source': 'cache',
    'simulated_rain': true,
    'current': {'temperature_2m': 29.4, 'relative_humidity_2m': 61, 'wind_speed_10m': 9, 'weather_code': 2},
    'daily': [
      {'date': '2026-12-11', 'rain_mm': 0, 'tmax': 30, 'tmin': 19},
      {'date': '2026-12-12', 'rain_mm': 90, 'tmax': 27, 'tmin': 20},
    ],
  },
  '/api/plots/PLOT-001/irrigation': {
    'action': 'irrigate_today',
    'days_until': 0,
    'amount_mm': 18.0,
    'gross_mm': 24.0,
    'litres': 101000,
    'simulated': true,
    'why': ['Moisture 18% is below the refill point 22%.'],
    'warnings': [],
    'daily': [],
    'disclaimer': 'Advisory. Confirm with your local agriculture officer.',
  },
  '/api/plots/PLOT-001/alerts?limit=30': [
    {
      'id': 7,
      'type': 'low_moisture',
      'severity': 'critical',
      'message': 'Soil is too dry',
      'reason': 'Moisture 18% < 20%',
      'created_at': '2026-12-11T10:00:00Z',
      'acknowledged': false,
      'simulated': true,
    },
  ],
  '/api/demo/state': {
    'running': true,
    'all': {'dry_spell': true},
    'plots': {},
    'pest_requests': {},
    'available': {
      'dry_spell': {'label': 'Dry spell'},
      'pest_spotted': {'label': 'Pest spotted', 'momentary': true},
    },
  },
};

class FakeApi extends ApiClient {
  FakeApi({super.cache}) : super('http://fake');

  bool online = true;
  final posts = <String>[];

  @override
  Future<dynamic> fetch(String path) async {
    if (!online) throw Exception('no network');
    if (!responses.containsKey(path)) throw ApiException('missing $path', statusCode: 404);
    return jsonDecode(jsonEncode(responses[path]));
  }

  @override
  Future<dynamic> send(String path, Map<String, dynamic> body, {Duration? timeout}) async {
    posts.add(path);
    if (path == '/api/ask') {
      return {
        'question': body['question'],
        'mode': 'generated',
        'answer': 'Remove infected leaves and spray copper oxychloride [1].',
        'sources': [
          {'n': 1, 'source': 'ICAR tomato guide', 'url': 'https://icar.org.in', 'official': true},
        ],
        'cited': [1],
        'safety_notes': ['Wear gloves when spraying.'],
        'disclaimer': 'Advisory. Confirm with your local agriculture officer.',
      };
    }
    return {};
  }
}

Future<(FakeApi, LocalStores)> pumpApp(WidgetTester tester, {bool onboarded = true, String lang = 'en', Widget? home}) async {
  tester.view.physicalSize = const Size(1080, 3000);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  final stores = LocalStores.memory();
  await stores.settings.put('app_settings', jsonEncode(AppSettings(onboarded: onboarded, languageCode: lang).toJson()));
  final api = FakeApi(cache: stores.cache);
  await tester.pumpWidget(ProviderScope(
    overrides: [
      localStoresProvider.overrideWithValue(stores),
      apiClientProvider.overrideWithValue(api),
    ],
    child: home == null
        ? const AgriSenseApp()
        : Consumer(builder: (context, ref, _) => MaterialApp(
              localizationsDelegates: AppLocalizations.localizationsDelegates,
              supportedLocales: AppLocalizations.supportedLocales,
              home: home,
            )),
  ));
  await tester.pumpAndSettle();
  return (api, stores);
}

void main() {
  testWidgets('first launch shows onboarding with language choice and mock OTP', (tester) async {
    await pumpApp(tester, onboarded: false);
    expect(find.text('Choose your language'), findsOneWidget);
    await tester.tap(find.text('Send OTP'));
    await tester.pumpAndSettle();
    expect(find.text('Demo: enter 123456'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'OTP'), '123456');
    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();
    expect(find.text('Today\'s actions'), findsOneWidget);
  });

  testWidgets('home shows weather, today\'s action, top alert and Simulated badges', (tester) async {
    await pumpApp(tester);
    for (final tab in ['Home', 'Plots', 'Scan', 'Market', 'Alerts']) {
      expect(find.text(tab), findsWidgets);
    }
    expect(find.text('29°C'), findsOneWidget);
    expect(find.text('Heavy rain added by the Demo Control Panel.'), findsOneWidget);
    expect(find.textContaining('Irrigate today'), findsOneWidget);
    expect(find.text('Soil is too dry'), findsOneWidget);
    expect(find.text('Simulated'), findsWidgets);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('plot detail Advice tab has Why? and the advisory label', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.textContaining('Irrigate today'));
    await tester.pumpAndSettle();
    expect(find.text('Apply 24.0 mm (about 101000 litres)'), findsOneWidget);
    await tester.tap(find.text('Why?'));
    await tester.pumpAndSettle();
    expect(find.text('Moisture 18% is below the refill point 22%.'), findsOneWidget);
    expect(find.text('Advisory. Confirm with your local agriculture officer.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('offline: saved data still shows with the offline banner', (tester) async {
    final (api, _) = await pumpApp(tester);
    api.online = false;
    final container = ProviderScope.containerOf(tester.element(find.byType(AgriSenseApp)));
    container.invalidate(plotsProvider);
    container.invalidate(irrigationProvider);
    await tester.pumpAndSettle();
    expect(find.textContaining('Offline. Showing data saved'), findsOneWidget);
    expect(find.textContaining('Irrigate today'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('alerts can be acknowledged', (tester) async {
    final (api, _) = await pumpApp(tester);
    await tester.tap(find.text('Alerts').last);
    await tester.pumpAndSettle();
    expect(find.text('Why?: Moisture 18% < 20%'), findsOneWidget);
    await tester.tap(find.text('Mark as seen'));
    await tester.pumpAndSettle();
    expect(api.posts, contains('/api/plots/PLOT-001/alerts/7/ack'));
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Hindi changes the labels', (tester) async {
    await pumpApp(tester, lang: 'hi');
    expect(find.textContaining('आज सिंचाई करें'), findsOneWidget);
    expect(find.text('होम'), findsWidgets);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Ask AgriSense shows the answer, sources and advisory', (tester) async {
    await pumpApp(tester, home: const AskScreen());
    await tester.enterText(find.byType(TextField), 'tomato leaf spots?');
    await tester.tap(find.byIcon(Icons.send));
    await tester.pumpAndSettle();
    expect(find.text('Remove infected leaves and spray copper oxychloride [1].'), findsOneWidget);
    expect(find.text('ICAR tomato guide'), findsOneWidget);
    expect(find.text('Official'), findsOneWidget);
    expect(find.text('Wear gloves when spraying.'), findsOneWidget);
    expect(find.text('Advisory. Confirm with your local agriculture officer.'), findsOneWidget);
  });

  testWidgets('Demo Control Panel shows scenarios and sends switches', (tester) async {
    final (api, _) = await pumpApp(tester, home: const DemoPanelScreen());
    expect(find.text('Dry spell'), findsOneWidget);
    expect(find.text('Pest spotted'), findsOneWidget);
    await tester.tap(find.text('Send'));
    await tester.pumpAndSettle();
    expect(api.posts, contains('/api/demo/scenario'));
    await tester.tap(find.text('Reset demo'));
    await tester.pumpAndSettle();
    expect(api.posts, contains('/api/demo/reset'));
    await tester.pumpWidget(const SizedBox());
  });

  test('Plot geometry flips GeoJSON [lon, lat] to [lat, lon]', () async {
    final plot = (await FakeApi().fetchPlots()).first;
    expect(plot.boundary.first, [16.5070, 80.6470]);
  });
}
