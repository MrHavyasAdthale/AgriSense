import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../../settings.dart';

const languages = {'en': 'English', 'hi': 'हिन्दी', 'te': 'తెలుగు'};

/// Settings: language (EN/HI/TE), theme, server address.
class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(settingsProvider);
    final notifier = ref.read(settingsProvider.notifier);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.menuSettings)),
      body: ListView(padding: const EdgeInsets.all(12), children: [
        Text(l10n.menuLanguage, style: Theme.of(context).textTheme.titleMedium),
        RadioGroup<String>(
          groupValue: s.languageCode,
          onChanged: (v) => notifier.update((s) => s.copyWith(languageCode: v)),
          child: Column(children: [
            for (final e in languages.entries)
              RadioListTile<String>(value: e.key, title: Text(e.value), minTileHeight: 52),
          ]),
        ),
        const Divider(),
        Text(l10n.theme, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        SegmentedButton<ThemeMode>(
          segments: [
            ButtonSegment(value: ThemeMode.light, icon: const Icon(Icons.light_mode), label: Text(l10n.themeLight)),
            ButtonSegment(value: ThemeMode.dark, icon: const Icon(Icons.dark_mode), label: Text(l10n.themeDark)),
            ButtonSegment(value: ThemeMode.system, icon: const Icon(Icons.phone_android), label: Text(l10n.themeSystem)),
          ],
          selected: {s.themeMode},
          onSelectionChanged: (v) => notifier.update((s) => s.copyWith(themeMode: v.first)),
        ),
        const Divider(height: 32),
        ListTile(
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.dns_outlined),
          title: Text(l10n.serverAddress),
          subtitle: Text(s.apiUrl),
          trailing: const Icon(Icons.edit),
          onTap: () async {
            final controller = TextEditingController(text: s.apiUrl);
            final url = await showDialog<String>(
              context: context,
              builder: (ctx) => AlertDialog(
                title: Text(l10n.serverAddress),
                content: TextField(
                  controller: controller,
                  keyboardType: TextInputType.url,
                  decoration: InputDecoration(helperText: l10n.serverHelp),
                ),
                actions: [
                  TextButton(onPressed: () => Navigator.pop(ctx), child: Text(l10n.cancel)),
                  FilledButton(onPressed: () => Navigator.pop(ctx, controller.text.trim()), child: Text(l10n.save)),
                ],
              ),
            );
            if (url != null && url.startsWith('http')) {
              await notifier.update((s) => s.copyWith(apiUrl: url.replaceAll(RegExp(r'/+$'), '')));
            }
          },
        ),
      ]),
    );
  }
}
