import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../widgets/async_view.dart';
import '../widgets/plot_tile.dart';

/// S3 Plots list. Plot map and editing (F1) arrive in Phase 1.
class PlotsScreen extends ConsumerWidget {
  const PlotsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return AsyncView(
      value: ref.watch(plotsProvider),
      onRetry: () => ref.invalidate(plotsProvider),
      builder: (plots) => plots.isEmpty
          ? Center(child: Text(AppLocalizations.of(context).noPlots))
          : RefreshIndicator(
              onRefresh: () => ref.refresh(plotsProvider.future),
              child: ListView(
                padding: const EdgeInsets.all(12),
                children: [for (final p in plots) PlotTile(plot: p)],
              ),
            ),
    );
  }
}
