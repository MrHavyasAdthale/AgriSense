import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../widgets/placeholder_view.dart';

/// S9 Alerts. Smart alerts (F7) arrive in Phase 2.
class AlertsScreen extends StatelessWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context) =>
      PlaceholderView(icon: Icons.notifications_outlined, title: AppLocalizations.of(context).tabAlerts);
}
