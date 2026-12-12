import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../l10n/gen/app_localizations.dart';
import '../providers.dart';
import '../settings.dart';
import 'screens/alerts_screen.dart';
import 'screens/ask_screen.dart';
import 'screens/demo_panel_screen.dart';
import 'screens/home_screen.dart';
import 'screens/market_screen.dart';
import 'screens/plots_screen.dart';
import 'screens/scan_screen.dart';
import 'screens/settings_screen.dart';
import 'widgets/common.dart';
import 'widgets/placeholder_view.dart';

/// Bottom navigation with 5 tabs plus the side menu (spec 7.2).
class AppShell extends ConsumerStatefulWidget {
  const AppShell({super.key});

  @override
  ConsumerState<AppShell> createState() => _AppShellState();
}

class _AppShellState extends ConsumerState<AppShell> {
  int _index = 0;

  void _goTo(int index) => setState(() => _index = index);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final openAlerts = (ref.watch(allAlertsProvider).value ?? const []).where((a) => !a.acknowledged).length;
    final tabs = <(String, IconData, Widget)>[
      (l10n.tabHome, Icons.home_outlined, HomeScreen(onNavigate: _goTo)),
      (l10n.tabPlots, Icons.grid_view_outlined, const PlotsScreen()),
      (l10n.tabScan, Icons.camera_alt_outlined, const ScanScreen()),
      (l10n.tabMarket, Icons.storefront_outlined, const MarketScreen()),
      (l10n.tabAlerts, Icons.notifications_outlined, const AlertsScreen()),
    ];
    final farm = ref.watch(settingsProvider.select((s) => s.farmName));

    return Scaffold(
      appBar: AppBar(
        title: Text(_index == 0 && farm.isNotEmpty ? farm : tabs[_index].$1),
        actions: [
          IconButton(
            tooltip: l10n.askAgriSense,
            icon: const Icon(Icons.forum_outlined),
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const AskScreen())),
          ),
        ],
      ),
      drawer: const _SideMenu(),
      body: Column(children: [
        const OfflineBanner(),
        Expanded(
          child: IndexedStack(index: _index, children: [
            for (var i = 0; i < tabs.length; i++) TickerMode(enabled: i == _index, child: tabs[i].$3),
          ]),
        ),
      ]),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: _goTo,
        destinations: [
          for (var i = 0; i < tabs.length; i++)
            NavigationDestination(
              icon: i == 4 && openAlerts > 0
                  ? Badge(label: Text('$openAlerts'), child: Icon(tabs[i].$2))
                  : Icon(tabs[i].$2),
              label: tabs[i].$1,
            ),
        ],
      ),
    );
  }
}

class _SideMenu extends ConsumerWidget {
  const _SideMenu();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(settingsProvider);
    void push(Widget page) {
      Navigator.of(context).pop();
      Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));
    }

    Widget placeholder(String label, IconData icon) => Scaffold(
          appBar: AppBar(title: Text(label)),
          body: PlaceholderView(icon: icon, title: label),
        );

    return NavigationDrawer(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(28, 24, 16, 16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(l10n.appTitle, style: Theme.of(context).textTheme.headlineSmall),
            if (s.farmerName.isNotEmpty || s.farmName.isNotEmpty)
              Text([s.farmerName, s.farmName].where((x) => x.isNotEmpty).join(' · ')),
          ]),
        ),
        for (final (label, icon, page) in <(String, IconData, Widget Function())>[
          (l10n.askAgriSense, Icons.forum_outlined, () => const AskScreen()),
          (l10n.menuDemoPanel, Icons.tune, () => const DemoPanelScreen()),
          (l10n.menuLanguage, Icons.translate, () => const SettingsScreen()),
          (l10n.menuSettings, Icons.settings_outlined, () => const SettingsScreen()),
          (l10n.menuProfile, Icons.person_outline, () => placeholder(l10n.menuProfile, Icons.person_outline)),
          (l10n.menuDiary, Icons.menu_book_outlined, () => placeholder(l10n.menuDiary, Icons.menu_book_outlined)),
        ])
          ListTile(leading: Icon(icon), title: Text(label), minTileHeight: 56, onTap: () => push(page())),
        ListTile(
          leading: const Icon(Icons.info_outline),
          title: Text(l10n.menuAbout),
          minTileHeight: 56,
          onTap: () {
            Navigator.of(context).pop();
            showAboutDialog(
              context: context,
              applicationName: l10n.appTitle,
              applicationVersion: '0.7.1',
              children: [Text(l10n.aboutText)],
            );
          },
        ),
      ],
    );
  }
}
