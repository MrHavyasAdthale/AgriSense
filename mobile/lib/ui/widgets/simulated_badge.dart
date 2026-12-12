import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';

/// Shown on every piece of data that comes from a simulated robot (spec M12, N1).
class SimulatedBadge extends StatelessWidget {
  const SimulatedBadge({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final scheme = Theme.of(context).colorScheme;
    return Tooltip(
      message: l10n.simulatedExplainer,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
        decoration: BoxDecoration(
          color: scheme.tertiaryContainer,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.smart_toy_outlined, size: 14, color: scheme.onTertiaryContainer),
            const SizedBox(width: 4),
            Text(
              l10n.simulated,
              style: TextStyle(fontSize: 12, color: scheme.onTertiaryContainer),
            ),
          ],
        ),
      ),
    );
  }
}
