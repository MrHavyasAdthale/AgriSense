import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'config.dart';
import 'data/api_client.dart';
import 'data/models.dart';

final apiClientProvider = Provider<ApiClient>((ref) => ApiClient(apiBaseUrl));

final plotsProvider = FutureProvider<List<Plot>>(
  (ref) => ref.watch(apiClientProvider).fetchPlots(),
);

final latestReadingProvider = FutureProvider.family<SensorReading?, String>(
  (ref, plotId) => ref.watch(apiClientProvider).fetchLatestReading(plotId),
);
