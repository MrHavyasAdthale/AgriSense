import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';

class PlaceholderView extends StatelessWidget {
  const PlaceholderView({super.key, required this.icon, required this.title});

  final IconData icon;
  final String title;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 64, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 12),
          Text(title, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 4),
          Text(AppLocalizations.of(context).comingSoon),
        ],
      ),
    );
  }
}
