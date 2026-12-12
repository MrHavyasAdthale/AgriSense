import 'package:fl_chart/fl_chart.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../labels.dart';
import '../widgets/common.dart';
import '../widgets/simulated_badge.dart';
import 'ask_screen.dart';

/// S4 Plot detail: Live, History, Advice (with Why?), Crops.
class PlotDetailScreen extends ConsumerWidget {
  const PlotDetailScreen({super.key, required this.plot, this.initialTab = 0});
  final Plot plot;
  final int initialTab;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return DefaultTabController(
      length: 4,
      initialIndex: initialTab,
      child: Scaffold(
        appBar: AppBar(
          title: Text(plot.name),
          bottom: TabBar(isScrollable: true, tabs: [
            Tab(text: l10n.tabLive),
            Tab(text: l10n.tabHistory),
            Tab(text: l10n.tabAdvice),
            Tab(text: l10n.tabCrops),
          ]),
        ),
        floatingActionButton: FloatingActionButton.extended(
          heroTag: 'ask-${plot.id}',
          icon: const Icon(Icons.forum_outlined),
          label: Text(l10n.askAboutPlot),
          onPressed: () => Navigator.of(context)
              .push(MaterialPageRoute<void>(builder: (_) => AskScreen(plotId: plot.id, plotName: plot.name))),
        ),
        body: Column(children: [
          const OfflineBanner(),
          Expanded(
            child: TabBarView(children: [
              _LiveTab(plot: plot),
              _HistoryTab(plot: plot),
              _AdviceTab(plot: plot),
              _CropsTab(plot: plot),
            ]),
          ),
        ]),
      ),
    );
  }
}

Widget _loading() => const Center(child: CircularProgressIndicator());
Widget _error(BuildContext context, VoidCallback retry) => Center(
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Icon(Icons.cloud_off, size: 48),
        Text(AppLocalizations.of(context).loadError),
        const SizedBox(height: 8),
        FilledButton(onPressed: retry, child: Text(AppLocalizations.of(context).retry)),
      ]),
    );

class _LiveTab extends ConsumerWidget {
  const _LiveTab({required this.plot});
  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AutoRefresh(
      refresh: (ref) {
        ref.invalidate(contextProvider(plot.id));
        ref.invalidate(latestReadingProvider(plot.id));
      },
      child: ref.watch(contextProvider(plot.id)).when(
            loading: _loading,
            error: (_, _) => _error(context, () => ref.invalidate(contextProvider(plot.id))),
            data: (ctx) {
              final r = ctx['latest_reading'] as Map<String, dynamic>?;
              final devices = (ctx['devices'] as List?) ?? [];
              final metrics = <(String, String, IconData, Object?)>[
                (l10n.soilMoisture, '%', Icons.water_drop_outlined, r?['soil_moisture']),
                (l10n.soilTemp, '°C', Icons.thermostat, r?['soil_temp']),
                (l10n.airTemp, '°C', Icons.device_thermostat, r?['air_temp']),
                (l10n.humidity, '%', Icons.cloud_outlined, r?['humidity']),
                ('pH', '', Icons.science_outlined, r?['ph']),
                ('EC', ' dS/m', Icons.bolt_outlined, r?['ec']),
                ('N', ' mg/kg', Icons.grass, r?['n']),
                ('P', ' mg/kg', Icons.grass, r?['p']),
                ('K', ' mg/kg', Icons.grass, r?['k']),
              ];
              return ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 88), children: [
                if (r == null)
                  ListTile(leading: const Icon(Icons.sensors_off), title: Text(l10n.noReadings))
                else
                  Row(children: [
                    Expanded(
                        child: Text(l10n.lastUpdated(formatTime(context, DateTime.parse(r['timestamp'] as String))))),
                    if (r['mode'] == 'simulated') const SimulatedBadge(),
                  ]),
                const SizedBox(height: 8),
                GridView.count(
                  crossAxisCount: 3,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  childAspectRatio: 1.1,
                  mainAxisSpacing: 6,
                  crossAxisSpacing: 6,
                  children: [
                    for (final (label, unit, icon, value) in metrics)
                      Card(
                        margin: EdgeInsets.zero,
                        child: Padding(
                          padding: const EdgeInsets.all(8),
                          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                            Icon(icon, size: 20),
                            Text(value == null ? '--' : '${_fmt(value)}$unit',
                                style: Theme.of(context).textTheme.titleMedium, textAlign: TextAlign.center),
                            Text(label, style: Theme.of(context).textTheme.labelSmall, textAlign: TextAlign.center),
                          ]),
                        ),
                      ),
                  ],
                ),
                SectionTitle(l10n.devices),
                for (final d in devices.cast<Map<String, dynamic>>())
                  Card(
                    child: ListTile(
                      leading: Icon(d['unit_type'] == 'camera'
                          ? Icons.photo_camera_outlined
                          : d['unit_type'] == 'rover'
                              ? Icons.agriculture_outlined
                              : Icons.sensors),
                      title: Text('${d['id']}'),
                      subtitle: Text([
                        '${d['status']}',
                        if (d['battery'] != null) l10n.batteryValue('${d['battery']}'),
                        if (d['last_seen'] != null) formatTime(context, DateTime.parse(d['last_seen'] as String)),
                      ].join(' · ')),
                      trailing: d['mode'] == 'simulated' ? const SimulatedBadge() : null,
                    ),
                  ),
              ]);
            },
          ),
    );
  }

  static String _fmt(Object v) => v is num ? (v == v.roundToDouble() ? '${v.round()}' : v.toStringAsFixed(1)) : '$v';
}

class _HistoryTab extends ConsumerStatefulWidget {
  const _HistoryTab({required this.plot});
  final Plot plot;

  @override
  ConsumerState<_HistoryTab> createState() => _HistoryTabState();
}

class _HistoryTabState extends ConsumerState<_HistoryTab> {
  int _hours = 48;
  String _field = 'soil_moisture';

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final fields = {
      'soil_moisture': l10n.soilMoisture,
      'soil_temp': l10n.soilTemp,
      'air_temp': l10n.airTemp,
      'humidity': l10n.humidity,
    };
    final key = (widget.plot.id, _hours);
    final ctx = ref.watch(contextProvider(widget.plot.id)).value;
    final lab = ctx?['lab_test'] as Map<String, dynamic>?;
    return ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 88), children: [
      SegmentedButton<int>(
        segments: [
          ButtonSegment(value: 24, label: Text(l10n.hours24)),
          ButtonSegment(value: 48, label: Text(l10n.hours48)),
          ButtonSegment(value: 168, label: Text(l10n.days7)),
        ],
        selected: {_hours},
        onSelectionChanged: (s) => setState(() => _hours = s.first),
      ),
      const SizedBox(height: 8),
      Wrap(spacing: 6, children: [
        for (final e in fields.entries)
          ChoiceChip(
            label: Text(e.value),
            selected: _field == e.key,
            onSelected: (_) => setState(() => _field = e.key),
          ),
      ]),
      const SizedBox(height: 12),
      SizedBox(
        height: 240,
        child: ref.watch(historyProvider(key)).when(
              loading: _loading,
              error: (_, _) => _error(context, () => ref.invalidate(historyProvider(key))),
              data: (h) => _chart(context, (h['points'] as List).cast<Map<String, dynamic>>()),
            ),
      ),
      SectionTitle(l10n.labTest),
      if (lab == null)
        ListTile(leading: const Icon(Icons.science_outlined), title: Text(l10n.noLabTest))
      else
        Card(
          child: ListTile(
            leading: const Icon(Icons.science_outlined),
            title: Text('N ${lab['n'] ?? '--'} · P ${lab['p'] ?? '--'} · K ${lab['k'] ?? '--'}'),
            subtitle: Text('pH ${lab['ph'] ?? '--'} · OC ${lab['organic_carbon'] ?? '--'} · '
                '${lab['date']} · ${lab['source'] ?? ''}'),
          ),
        ),
    ]);
  }

  Widget _chart(BuildContext context, List<Map<String, dynamic>> points) {
    final l10n = AppLocalizations.of(context);
    final spots = <FlSpot>[];
    final times = <DateTime>[];
    for (final p in points) {
      final v = asDouble(p[_field]);
      if (v == null) continue;
      final t = DateTime.parse(p['t'] as String);
      times.add(t);
      spots.add(FlSpot(t.millisecondsSinceEpoch.toDouble(), v));
    }
    if (spots.isEmpty) return Center(child: Text(l10n.noReadings));
    final color = Theme.of(context).colorScheme.primary;
    final simulated = points.any((p) => p['simulated'] == true);
    return Column(children: [
      if (simulated) const Align(alignment: Alignment.centerRight, child: SimulatedBadge()),
      Expanded(
        child: LineChart(LineChartData(
          lineTouchData: const LineTouchData(enabled: true),
          gridData: const FlGridData(drawVerticalLine: false),
          borderData: FlBorderData(show: false),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(),
            rightTitles: const AxisTitles(),
            leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: true, reservedSize: 36)),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 28,
                interval: (spots.last.x - spots.first.x) / 3 + 1,
                getTitlesWidget: (v, meta) => SideTitleWidget(
                  meta: meta,
                  child: Text(
                    formatTime(context, DateTime.fromMillisecondsSinceEpoch(v.toInt())).split(', ').last,
                    style: const TextStyle(fontSize: 10),
                  ),
                ),
              ),
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: spots,
              isCurved: true,
              color: color,
              barWidth: 3,
              dotData: const FlDotData(show: false),
              belowBarData: BarAreaData(show: true, color: color.withValues(alpha: 0.12)),
            ),
          ],
        )),
      ),
    ]);
  }
}

class _AdviceTab extends ConsumerWidget {
  const _AdviceTab({required this.plot});
  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return ref.watch(irrigationProvider(plot.id)).when(
          loading: _loading,
          error: (_, _) => _error(context, () => ref.invalidate(irrigationProvider(plot.id))),
          data: (adv) {
            final action = adv['action'] as String?;
            final color = switch (action) {
              'irrigate_today' => statusRed,
              'irrigate_in_days' => statusAmber,
              'skip' => statusGreen,
              _ => Colors.grey,
            };
            final text = Theme.of(context).textTheme;
            return RefreshIndicator(
              onRefresh: () => ref.refresh(irrigationProvider(plot.id).future),
              child: ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 88), children: [
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Row(children: [
                        Icon(Icons.water_drop, color: color, size: 36),
                        const SizedBox(width: 12),
                        Expanded(child: Text(irrigationLabel(l10n, adv), style: text.headlineSmall)),
                        if (adv['simulated'] == true) const SimulatedBadge(),
                      ]),
                      if ((adv['amount_mm'] as num? ?? 0) > 0) ...[
                        const SizedBox(height: 8),
                        Text(l10n.irrigationAmount('${adv['gross_mm']}', '${adv['litres']}'), style: text.titleMedium),
                      ],
                      WhySection(reasons: (adv['why'] as List?) ?? const []),
                      WarningList(warnings: (adv['warnings'] as List?) ?? const []),
                      AdvisoryLabel(text: adv['disclaimer'] as String?),
                    ]),
                  ),
                ),
                SectionTitle(l10n.nextDays),
                for (final d in ((adv['daily'] as List?) ?? const []).cast<Map<String, dynamic>>())
                  ListTile(
                    dense: true,
                    title: Text(shortDay(context, d['date'] as String)),
                    subtitle: Text(l10n.dayWater('${d['etc_mm']}', '${d['rain_mm']}')),
                    trailing: Text('${d['moisture_pct_start']}%'),
                  ),
              ]),
            );
          },
        );
  }
}

class _CropsTab extends ConsumerWidget {
  const _CropsTab({required this.plot});
  final Plot plot;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return ref.watch(contextProvider(plot.id)).when(
          loading: _loading,
          error: (_, _) => _error(context, () => ref.invalidate(contextProvider(plot.id))),
          data: (ctx) {
            final crop = (ctx['crop'] as Map?) ?? {};
            final stage = crop['stage'] as Map?;
            final seasons = ((ctx['seasons'] as List?) ?? const []).cast<Map<String, dynamic>>();
            final plotInfo = (ctx['plot'] as Map?) ?? {};
            return ListView(padding: const EdgeInsets.fromLTRB(12, 12, 12, 88), children: [
              Card(
                child: ListTile(
                  leading: const Icon(Icons.eco, color: statusGreen, size: 36),
                  title: Text(crop['name'] as String? ?? l10n.noCrop),
                  subtitle: Text([
                    if (crop['variety'] != null) '${crop['variety']}',
                    if (crop['sowing_date'] != null) l10n.sownOn('${crop['sowing_date']}'),
                    if (stage != null) l10n.stageValue('${stage['name']}', '${stage['day']}'),
                  ].join('\n')),
                ),
              ),
              Card(
                child: ListTile(
                  leading: const Icon(Icons.landscape_outlined),
                  title: Text(l10n.soilAndWater),
                  subtitle: Text('${plotInfo['soil_type'] ?? '--'} · ${plotInfo['irrigation_source'] ?? '--'}'),
                ),
              ),
              SectionTitle(l10n.seasons),
              for (final s in seasons)
                ListTile(
                  leading: const Icon(Icons.calendar_month_outlined),
                  title: Text('${s['crop']}${s['variety'] != null ? ' (${s['variety']})' : ''}'),
                  subtitle: Text('${s['sowing_date']} → ${s['harvest_date'] ?? '…'}'),
                  trailing: s['yield_kg'] != null ? Text('${s['yield_kg']} kg') : null,
                ),
            ]);
          },
        );
  }
}
