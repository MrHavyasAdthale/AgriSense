import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../widgets/async_view.dart';
import '../widgets/plot_tile.dart';

/// S2 Home. Weather (F4), irrigation advice (F5) and alerts (F7) are added in later phases.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key, required this.onNavigate});

  final ValueChanged<int> onNavigate;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AsyncView(
      value: ref.watch(plotsProvider),
      onRetry: () => ref.invalidate(plotsProvider),
      builder: (plots) => ListView(
        padding: const EdgeInsets.all(12),
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _QuickButton(icon: Icons.camera_alt_outlined, label: l10n.quickScanLeaf, onTap: () => onNavigate(2)),
              _QuickButton(icon: Icons.add_location_alt_outlined, label: l10n.quickAddPlot, onTap: () => onNavigate(1)),
              _QuickButton(icon: Icons.storefront_outlined, label: l10n.quickViewPrices, onTap: () => onNavigate(3)),
            ],
          ),
          const SizedBox(height: 16),
          Text(l10n.todaysActions, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          for (final p in plots) PlotTile(plot: p),
        ],
      ),
    );
  }
}

class _QuickButton extends StatelessWidget {
  const _QuickButton({required this.icon, required this.label, required this.onTap});

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => FilledButton.tonalIcon(
        style: FilledButton.styleFrom(minimumSize: const Size(48, 48)),
        onPressed: onTap,
        icon: Icon(icon),
        label: Text(label),
      );
}
