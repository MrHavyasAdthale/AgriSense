import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../widgets/placeholder_view.dart';

/// S6 Scan. Disease detection (F6) arrives in Phase 3.
class ScanScreen extends StatelessWidget {
  const ScanScreen({super.key});

  @override
  Widget build(BuildContext context) =>
      PlaceholderView(icon: Icons.camera_alt_outlined, title: AppLocalizations.of(context).tabScan);
}
