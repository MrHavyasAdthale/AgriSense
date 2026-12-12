import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import 'common.dart';
import 'simulated_badge.dart';

Color parseHexColor(String hex) {
  final value = int.tryParse(hex.replaceFirst('#', ''), radix: 16) ?? 0x4CAF50;
  return Color(0xFF000000 | value);
}

/// Plot row: colour, crop, area, latest moisture and a green/amber/red health dot.
class PlotTile extends ConsumerWidget {
  const PlotTile({super.key, required this.plot, this.onTap});

  final Plot plot;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final reading = ref.watch(latestReadingProvider(plot.id)).value;
    final health = plotHealth(ref.watch(plotAlertsProvider(plot.id)).value ?? const []);
    final moisture = reading?.soilMoisture;

    return Card(
      child: ListTile(
        minTileHeight: 72,
        onTap: onTap,
        leading: CircleAvatar(backgroundColor: parseHexColor(plot.color), child: const Icon(Icons.eco, color: Colors.white)),
        title: Row(children: [
          Flexible(child: Text(plot.name, overflow: TextOverflow.ellipsis)),
          const SizedBox(width: 6),
          Icon(severityIcon(health), color: severityColor(health), size: 18),
        ]),
        subtitle: Text(
          '${plot.currentCrop ?? l10n.noCrop} · '
          '${l10n.plotArea(plot.areaAcres.toStringAsFixed(2), plot.areaHectares.toStringAsFixed(2))}',
        ),
        trailing: moisture == null
            ? null
            : Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text('${moisture.toStringAsFixed(1)}%', style: Theme.of(context).textTheme.titleMedium),
                  if (reading!.simulated) const SimulatedBadge(),
                ],
              ),
      ),
    );
  }
}
