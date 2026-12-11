import 'package:material_ui/material_ui.dart';

import '../l10n/gen/app_localizations.dart';
import 'screens/alerts_screen.dart';
import 'screens/home_screen.dart';
import 'screens/market_screen.dart';
import 'screens/plots_screen.dart';
import 'screens/scan_screen.dart';
import 'widgets/placeholder_view.dart';

/// Bottom navigation with 5 tabs plus the side menu (spec 7.2).
class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _index = 0;

  void _goTo(int index) => setState(() => _index = index);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final tabs = <(String, IconData, Widget)>[
      (l10n.tabHome, Icons.home_outlined, HomeScreen(onNavigate: _goTo)),
      (l10n.tabPlots, Icons.grid_view_outlined, const PlotsScreen()),
      (l10n.tabScan, Icons.camera_alt_outlined, const ScanScreen()),
      (l10n.tabMarket, Icons.storefront_outlined, const MarketScreen()),
      (l10n.tabAlerts, Icons.notifications_outlined, const AlertsScreen()),
    ];

    return Scaffold(
      appBar: AppBar(title: Text(tabs[_index].$1)),
      drawer: const _SideMenu(),
      body: IndexedStack(index: _index, children: [for (final t in tabs) t.$3]),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: _goTo,
        destinations: [
          for (final t in tabs) NavigationDestination(icon: Icon(t.$2), label: t.$1),
        ],
      ),
    );
  }
}

class _SideMenu extends StatelessWidget {
  const _SideMenu();

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final items = <(String, IconData)>[
      (l10n.menuProfile, Icons.person_outline),
      (l10n.menuLanguage, Icons.translate),
      (l10n.menuDiary, Icons.menu_book_outlined),
      (l10n.menuSettings, Icons.settings_outlined),
      (l10n.menuDemoPanel, Icons.tune),
      (l10n.menuAbout, Icons.info_outline),
    ];
    return NavigationDrawer(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(28, 24, 16, 16),
          child: Text(l10n.appTitle, style: Theme.of(context).textTheme.headlineSmall),
        ),
        for (final (label, icon) in items)
          ListTile(
            leading: Icon(icon),
            title: Text(label),
            minTileHeight: 56,
            onTap: () {
              Navigator.of(context).pop();
              Navigator.of(context).push(MaterialPageRoute<void>(
                builder: (_) => Scaffold(
                  appBar: AppBar(title: Text(label)),
                  body: PlaceholderView(icon: icon, title: label),
                ),
              ));
            },
          ),
      ],
    );
  }
}
