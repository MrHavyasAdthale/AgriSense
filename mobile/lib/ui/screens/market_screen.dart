import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../widgets/placeholder_view.dart';

/// S8 Market. Prices (F11) arrive in Phase 4.
class MarketScreen extends StatelessWidget {
  const MarketScreen({super.key});

  @override
  Widget build(BuildContext context) =>
      PlaceholderView(icon: Icons.storefront_outlined, title: AppLocalizations.of(context).tabMarket);
}
