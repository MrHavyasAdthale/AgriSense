import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'data/api_client.dart';
import 'data/models.dart';
import 'settings.dart';

final apiClientProvider = Provider<ApiClient>((ref) {
  final url = ref.watch(settingsProvider.select((s) => s.apiUrl));
  return ApiClient(url, cache: ref.watch(localStoresProvider).cache);
});

final plotsProvider = FutureProvider<List<Plot>>((ref) => ref.watch(apiClientProvider).fetchPlots());

final latestReadingProvider = FutureProvider.family<SensorReading?, String>(
  (ref, plotId) => ref.watch(apiClientProvider).fetchLatestReading(plotId),
);

final weatherProvider = FutureProvider.family<Map<String, dynamic>, String>(
  (ref, plotId) => ref.watch(apiClientProvider).weather(plotId),
);

final irrigationProvider = FutureProvider.family<Map<String, dynamic>, String>(
  (ref, plotId) => ref.watch(apiClientProvider).irrigation(plotId),
);

final contextProvider = FutureProvider.family<Map<String, dynamic>, String>(
  (ref, plotId) => ref.watch(apiClientProvider).context(plotId),
);

final historyProvider = FutureProvider.family<Map<String, dynamic>, (String, int)>(
  (ref, key) => ref.watch(apiClientProvider).history(key.$1, key.$2),
);

final plotAlertsProvider = FutureProvider.family<List<AlertItem>, String>(
  (ref, plotId) => ref.watch(apiClientProvider).alerts(plotId),
);

/// All alerts on the farm, open ones first, then by severity, then newest (spec S9).
final allAlertsProvider = FutureProvider<List<AlertItem>>((ref) async {
  final plots = await ref.watch(plotsProvider.future);
  final lists = await Future.wait([for (final p in plots) ref.watch(plotAlertsProvider(p.id).future)]);
  final all = [for (final l in lists) ...l]..sort((a, b) {
      if (a.acknowledged != b.acknowledged) return a.acknowledged ? 1 : -1;
      if (a.rank != b.rank) return b.rank.compareTo(a.rank);
      return b.createdAt.compareTo(a.createdAt);
    });
  return all;
});

final demoStateProvider = FutureProvider<Map<String, dynamic>>((ref) => ref.watch(apiClientProvider).demoState());

/// Worst open alert per plot: 2 critical (red), 1 warning (amber), 0 healthy (green).
int plotHealth(List<AlertItem> alerts) =>
    alerts.where((a) => !a.acknowledged).fold(0, (w, a) => a.rank > w ? a.rank : w);
