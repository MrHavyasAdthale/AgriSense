import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import 'simulated_badge.dart';

Color parseHexColor(String hex) {
  final value = int.tryParse(hex.replaceFirst('#', ''), radix: 16) ?? 0x4CAF50;
  return Color(0xFF000000 | value);
}

class PlotTile extends ConsumerWidget {
  const PlotTile({super.key, required this.plot});

  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final reading = ref.watch(latestReadingProvider(plot.id)).value;
    final moisture = reading?.soilMoisture;

    return Card(
      child: ListTile(
        minTileHeight: 72,
        leading: CircleAvatar(backgroundColor: parseHexColor(plot.color), child: const Icon(Icons.eco, color: Colors.white)),
        title: Text(plot.name),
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
