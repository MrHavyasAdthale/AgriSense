import 'package:agrisense/app.dart';
import 'package:agrisense/data/api_client.dart';
import 'package:agrisense/data/models.dart';
import 'package:agrisense/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeApi extends ApiClient {
  FakeApi() : super('http://fake');

  @override
  Future<List<Plot>> fetchPlots() async => [
        Plot.fromJson({
          'id': 'PLOT-001',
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
        }),
      ];

  @override
  Future<SensorReading?> fetchLatestReading(String plotId) async =>
      SensorReading(timestamp: DateTime.utc(2026, 12, 11), simulated: true, soilMoisture: 32.4);
}

void main() {
  testWidgets('shows 5 tabs, plots and the Simulated badge', (tester) async {
    await tester.pumpWidget(ProviderScope(
      overrides: [apiClientProvider.overrideWithValue(FakeApi())],
      child: const AgriSenseApp(),
    ));
    await tester.pumpAndSettle();

    for (final tab in ['Home', 'Plots', 'Scan', 'Market', 'Alerts']) {
      expect(find.text(tab), findsWidgets);
    }
    expect(find.text('North Field'), findsOneWidget);
    expect(find.text('32.4%'), findsOneWidget);
    expect(find.text('Simulated'), findsOneWidget);
  });

  test('Plot.fromJson flips GeoJSON [lon, lat] to [lat, lon]', () async {
    final plot = (await FakeApi().fetchPlots()).first;
    expect(plot.boundary.first, [16.5070, 80.6470]);
  });
}
