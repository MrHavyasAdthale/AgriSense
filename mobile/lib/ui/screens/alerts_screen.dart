import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../widgets/async_view.dart';
import '../widgets/common.dart';
import '../widgets/simulated_badge.dart';

/// S9 Alerts (F7): open alerts first, worst first, each with its reason and an acknowledge button.
class AlertsScreen extends ConsumerWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AutoRefresh(
      refresh: (ref) => ref.invalidate(plotAlertsProvider),
      child: AsyncView(
        value: ref.watch(allAlertsProvider),
        onRetry: () => ref.invalidate(allAlertsProvider),
        builder: (alerts) => RefreshIndicator(
          onRefresh: () async {
            ref.invalidate(plotAlertsProvider);
            await ref.read(allAlertsProvider.future);
          },
          child: alerts.isEmpty
              ? ListView(children: [
                  const SizedBox(height: 120),
                  const Icon(Icons.check_circle, color: statusGreen, size: 64),
                  Center(child: Text(l10n.noOpenAlerts)),
                ])
              : ListView(
                  padding: const EdgeInsets.all(12),
                  children: [for (final a in alerts) AlertCard(alert: a)],
                ),
        ),
      ),
    );
  }
}

class AlertCard extends ConsumerWidget {
  const AlertCard({super.key, required this.alert, this.compact = false});
  final AlertItem alert;
  final bool compact;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final plots = ref.watch(plotsProvider).value ?? const <Plot>[];
    final plotName = plots.where((p) => p.id == alert.plotId).map((p) => p.name).firstOrNull ?? alert.plotId;
    final color = alert.acknowledged ? Colors.grey : severityColor(alert.rank);
    return Card(
      shape: RoundedRectangleBorder(
        side: BorderSide(color: color, width: 1.5),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(severityIcon(alert.rank), color: color),
            const SizedBox(width: 8),
            Expanded(child: Text(alert.message, style: Theme.of(context).textTheme.titleSmall)),
            if (alert.simulated) const SimulatedBadge(),
          ]),
          const SizedBox(height: 4),
          Text('$plotName · ${formatTime(context, alert.createdAt)}', style: Theme.of(context).textTheme.labelSmall),
          if (!compact && alert.reason != null) ...[
            const SizedBox(height: 6),
            Text('${l10n.why}: ${alert.reason}'),
          ],
          if (!compact)
            Align(
              alignment: Alignment.centerRight,
              child: alert.acknowledged
                  ? Padding(
                      padding: const EdgeInsets.only(top: 8),
                      child: Text(l10n.acknowledged, style: const TextStyle(color: Colors.grey)),
                    )
                  : TextButton.icon(
                      style: TextButton.styleFrom(minimumSize: const Size(48, 48)),
                      icon: const Icon(Icons.done),
                      label: Text(l10n.acknowledge),
                      onPressed: () async {
                        try {
                          await ref.read(apiClientProvider).ackAlert(alert.plotId, alert.id);
                          ref.invalidate(plotAlertsProvider(alert.plotId));
                        } catch (_) {
                          if (context.mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(l10n.loadError)));
                          }
                        }
                      },
                    ),
            ),
        ]),
      ),
    );
  }
}
