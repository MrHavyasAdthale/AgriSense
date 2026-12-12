import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../labels.dart';
import '../widgets/async_view.dart';
import '../widgets/common.dart';
import '../widgets/simulated_badge.dart';
import 'alerts_screen.dart';
import 'ask_screen.dart';
import 'demo_panel_screen.dart';
import 'plot_detail_screen.dart';

/// S2 Home: weather (F4), today's actions per plot (F5), top alerts (F7), quick buttons.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key, required this.onNavigate});

  final ValueChanged<int> onNavigate;

  static void refreshAll(WidgetRef ref) {
    ref.invalidate(plotsProvider);
    ref.invalidate(irrigationProvider);
    ref.invalidate(plotAlertsProvider);
    ref.invalidate(latestReadingProvider);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AutoRefresh(
      refresh: refreshAll,
      child: AsyncView(
        value: ref.watch(plotsProvider),
        onRetry: () => ref.invalidate(plotsProvider),
        builder: (plots) => RefreshIndicator(
          onRefresh: () async {
            refreshAll(ref);
            ref.invalidate(weatherProvider);
            await ref.read(plotsProvider.future);
          },
          child: ListView(
            padding: const EdgeInsets.all(12),
            children: [
              if (plots.isNotEmpty) _WeatherCard(plot: plots.first),
              const SizedBox(height: 12),
              Wrap(spacing: 8, runSpacing: 8, children: [
                _QuickButton(
                  icon: Icons.forum_outlined,
                  label: l10n.askAgriSense,
                  onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const AskScreen())),
                ),
                _QuickButton(icon: Icons.camera_alt_outlined, label: l10n.quickScanLeaf, onTap: () => onNavigate(2)),
                _QuickButton(icon: Icons.storefront_outlined, label: l10n.quickViewPrices, onTap: () => onNavigate(3)),
                _QuickButton(
                  icon: Icons.tune,
                  label: l10n.menuDemoPanel,
                  onTap: () =>
                      Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const DemoPanelScreen())),
                ),
              ]),
              SectionTitle(l10n.todaysActions),
              if (plots.isEmpty) Text(l10n.noPlots),
              for (final p in plots) _ActionTile(plot: p),
              SectionTitle(
                l10n.topAlerts,
                trailing: TextButton(onPressed: () => onNavigate(4), child: Text(l10n.seeAll)),
              ),
              const _TopAlerts(),
            ],
          ),
        ),
      ),
    );
  }
}

class _WeatherCard extends ConsumerWidget {
  const _WeatherCard({required this.plot});
  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final w = ref.watch(weatherProvider(plot.id));
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: w.when(
          loading: () => const SizedBox(height: 96, child: Center(child: CircularProgressIndicator())),
          error: (_, _) => ListTile(leading: const Icon(Icons.cloud_off), title: Text(l10n.weatherUnavailable)),
          data: (data) {
            final cur = (data['current'] as Map?) ?? {};
            final daily = (data['daily'] as List?) ?? [];
            final temp = asDouble(cur['temperature_2m']);
            final code = (cur['weather_code'] as num?)?.toInt();
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(weatherIcon(code), size: 48, color: Theme.of(context).colorScheme.primary),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(temp == null ? '--' : '${temp.round()}°C', style: text.headlineMedium),
                    Text(weatherLabel(l10n, code)),
                  ]),
                ),
                Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  if (cur['relative_humidity_2m'] != null)
                    Text(l10n.humidityValue('${(cur['relative_humidity_2m'] as num).round()}')),
                  if (cur['wind_speed_10m'] != null) Text(l10n.windValue('${(cur['wind_speed_10m'] as num).round()}')),
                ]),
              ]),
              if (data['simulated_rain'] == true)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Row(children: [
                    const SimulatedBadge(),
                    const SizedBox(width: 8),
                    Expanded(child: Text(l10n.simulatedRain)),
                  ]),
                ),
              const SizedBox(height: 12),
              SizedBox(
                height: 84,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  children: [
                    for (final d in daily.take(7))
                      Container(
                        width: 64,
                        margin: const EdgeInsets.only(right: 6),
                        padding: const EdgeInsets.all(4),
                        decoration: BoxDecoration(
                          color: Theme.of(context).colorScheme.surfaceContainerHighest,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: FittedBox(child: Column(mainAxisSize: MainAxisSize.min, children: [
                          Text(shortDay(context, d['date'] as String), style: text.labelSmall),
                          Text('${asDouble(d['tmax'])?.round() ?? '--'}°', style: text.titleSmall),
                          Text('${asDouble(d['rain_mm'])?.toStringAsFixed(0) ?? '0'} mm',
                              style: text.labelSmall?.copyWith(color: Colors.blue.shade700)),
                        ])),
                      ),
                  ],
                ),
              ),
              Text(
                data['source'] == 'none' ? l10n.weatherUnavailable : l10n.weatherSource,
                style: text.labelSmall,
              ),
            ]);
          },
        ),
      ),
    );
  }
}

class _ActionTile extends ConsumerWidget {
  const _ActionTile({required this.plot});
  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final adv = ref.watch(irrigationProvider(plot.id)).value;
    final health = plotHealth(ref.watch(plotAlertsProvider(plot.id)).value ?? const []);
    final action = adv?['action'] as String?;
    final color = switch (action) {
      'irrigate_today' => statusRed,
      'irrigate_in_days' => statusAmber,
      'skip' => statusGreen,
      _ => Colors.grey,
    };
    return Card(
      child: ListTile(
        minTileHeight: 72,
        leading: CircleAvatar(backgroundColor: color, child: Icon(Icons.water_drop, color: Colors.white)),
        title: Text(plot.name),
        subtitle: Text(adv == null
            ? l10n.loading
            : '${irrigationLabel(l10n, adv)}'
                '${(adv['litres'] as num? ?? 0) > 0 ? ' · ${l10n.litresValue('${adv['litres']}')}' : ''}'),
        trailing: Icon(severityIcon(health), color: severityColor(health)),
        onTap: () => Navigator.of(context)
            .push(MaterialPageRoute<void>(builder: (_) => PlotDetailScreen(plot: plot, initialTab: 2))),
      ),
    );
  }
}

class _TopAlerts extends ConsumerWidget {
  const _TopAlerts();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final alerts = ref.watch(allAlertsProvider).value;
    if (alerts == null) return const SizedBox.shrink();
    final open = alerts.where((a) => !a.acknowledged).take(3).toList();
    if (open.isEmpty) {
      return ListTile(
        leading: const Icon(Icons.check_circle, color: statusGreen),
        title: Text(l10n.noOpenAlerts),
      );
    }
    return Column(children: [for (final a in open) AlertCard(alert: a, compact: true)]);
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
