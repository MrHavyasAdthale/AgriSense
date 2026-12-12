import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/api_client.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../labels.dart';
import '../widgets/async_view.dart';
import '../widgets/common.dart';

/// F8 Demo Control Panel: switch scenarios for all plots or one plot, start/stop robots, reset.
class DemoPanelScreen extends ConsumerStatefulWidget {
  const DemoPanelScreen({super.key});

  @override
  ConsumerState<DemoPanelScreen> createState() => _DemoPanelScreenState();
}

class _DemoPanelScreenState extends ConsumerState<DemoPanelScreen> {
  String? _plotId; // null = all plots
  bool _busy = false;

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    final l10n = AppLocalizations.of(context);
    try {
      await action();
      ref.invalidate(demoStateProvider);
      // Forecast and alerts change with the scenario: refresh them soon.
      ref.invalidate(weatherProvider);
      ref.invalidate(irrigationProvider);
      ref.invalidate(plotAlertsProvider);
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(e.statusCode == 403 ? l10n.demoDisabled : e.message)));
      }
    } catch (_) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(l10n.loadError)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final api = ref.read(apiClientProvider);
    final plots = ref.watch(plotsProvider).value ?? const [];
    return Scaffold(
      appBar: AppBar(title: Text(l10n.menuDemoPanel)),
      body: AutoRefresh(
        refresh: (ref) => ref.invalidate(demoStateProvider),
        child: AsyncView(
          value: ref.watch(demoStateProvider),
          onRetry: () => ref.invalidate(demoStateProvider),
          builder: (state) {
            final available = ((state['available'] as Map?) ?? {}).cast<String, dynamic>();
            final allOn = ((state['all'] as Map?) ?? {}).cast<String, dynamic>();
            final perPlot = ((state['plots'] as Map?) ?? {}).cast<String, dynamic>();
            final plotOn = _plotId == null ? <String, dynamic>{} : ((perPlot[_plotId] as Map?) ?? {}).cast<String, dynamic>();
            final running = state['running'] != false;
            return AbsorbPointer(
              absorbing: _busy,
              child: ListView(padding: const EdgeInsets.all(12), children: [
                Card(
                  color: Theme.of(context).colorScheme.tertiaryContainer,
                  child: ListTile(leading: const Icon(Icons.smart_toy_outlined), title: Text(l10n.demoExplainer)),
                ),
                const SizedBox(height: 8),
                SwitchListTile(
                  minTileHeight: 56,
                  secondary: Icon(running ? Icons.play_circle : Icons.pause_circle,
                      color: running ? statusGreen : statusAmber),
                  title: Text(running ? l10n.robotsRunning : l10n.robotsStopped),
                  value: running,
                  onChanged: (v) => _run(() => api.setRobots(v)),
                ),
                const Divider(),
                DropdownButtonFormField<String?>(
                  initialValue: _plotId,
                  decoration: InputDecoration(labelText: l10n.applyTo, border: const OutlineInputBorder()),
                  items: [
                    DropdownMenuItem(value: null, child: Text(l10n.allPlots)),
                    for (final p in plots) DropdownMenuItem(value: p.id, child: Text(p.name)),
                  ],
                  onChanged: (v) => setState(() => _plotId = v),
                ),
                SectionTitle(l10n.scenarios),
                for (final e in available.entries) _scenarioTile(context, api, e.key, e.value as Map, allOn, plotOn),
                const SizedBox(height: 16),
                OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                  icon: const Icon(Icons.restart_alt),
                  label: Text(l10n.resetDemo),
                  onPressed: () => _run(api.resetDemo),
                ),
                if (_busy) const Padding(padding: EdgeInsets.all(16), child: LinearProgressIndicator()),
              ]),
            );
          },
        ),
      ),
    );
  }

  Widget _scenarioTile(BuildContext context, ApiClient api, String key, Map spec, Map<String, dynamic> allOn,
      Map<String, dynamic> plotOn) {
    final l10n = AppLocalizations.of(context);
    final label = scenarioLabel(l10n, key, spec['label'] as String? ?? key);
    if (spec['momentary'] == true) {
      return ListTile(
        minTileHeight: 56,
        leading: const Icon(Icons.bug_report_outlined),
        title: Text(label),
        trailing: FilledButton.tonal(
          onPressed: () => _run(() => api.setScenario(key, true, _plotId)),
          child: Text(l10n.trigger),
        ),
      );
    }
    final globalOn = allOn[key] == true;
    final on = _plotId == null ? globalOn : (plotOn[key] == true || globalOn);
    return SwitchListTile(
      minTileHeight: 56,
      title: Text(label),
      subtitle: _plotId != null && globalOn ? Text(l10n.onForAllPlots) : null,
      value: on,
      onChanged: _plotId != null && globalOn ? null : (v) => _run(() => api.setScenario(key, v, _plotId)),
    );
  }
}
