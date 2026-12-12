import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/api_client.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';

/// Status colours used everywhere: green ok, amber watch, red act now.
const statusGreen = Color(0xFF2E7D32);
const statusAmber = Color(0xFFF9A825);
const statusRed = Color(0xFFC62828);

Color severityColor(int rank) => switch (rank) { 2 => statusRed, 1 => statusAmber, _ => statusGreen };

IconData severityIcon(int rank) =>
    switch (rank) { 2 => Icons.error, 1 => Icons.warning_amber_rounded, _ => Icons.check_circle };

String formatTime(BuildContext context, DateTime t) {
  final locale = Localizations.localeOf(context).languageCode;
  return DateFormat('d MMM, HH:mm', locale).format(t.toLocal());
}

double? asDouble(Object? v) => (v as num?)?.toDouble();

/// Shown at the top of a screen while the app shows saved data (airplane mode).
class OfflineBanner extends ConsumerWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.watch(apiClientProvider);
    return ValueListenableBuilder<OfflineInfo?>(
      valueListenable: api.offline,
      builder: (context, info, _) {
        if (info == null) return const SizedBox.shrink();
        final scheme = Theme.of(context).colorScheme;
        return Material(
          color: scheme.errorContainer,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(children: [
              Icon(Icons.cloud_off, color: scheme.onErrorContainer, size: 20),
              const SizedBox(width: 8),
              Expanded(
                child: Text(AppLocalizations.of(context).offlineBanner(formatTime(context, info.savedAt)),
                    style: TextStyle(color: scheme.onErrorContainer)),
              ),
            ]),
          ),
        );
      },
    );
  }
}

/// Re-fetches the given providers every [every] while the widget is on screen.
class AutoRefresh extends ConsumerStatefulWidget {
  const AutoRefresh({super.key, required this.refresh, required this.child, this.every = const Duration(seconds: 10)});

  final void Function(WidgetRef ref) refresh;
  final Widget child;
  final Duration every;

  @override
  ConsumerState<AutoRefresh> createState() => _AutoRefreshState();
}

class _AutoRefreshState extends ConsumerState<AutoRefresh> {
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(widget.every, (_) {
      if (mounted && (TickerMode.valuesOf(context).enabled)) widget.refresh(ref);
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// "Advisory" label on every AI or rule-based recommendation (spec G1).
class AdvisoryLabel extends StatelessWidget {
  const AdvisoryLabel({super.key, this.text});
  final String? text;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.all(8),
      decoration: BoxDecoration(color: scheme.secondaryContainer, borderRadius: BorderRadius.circular(8)),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(Icons.info_outline, size: 18, color: scheme.onSecondaryContainer),
        const SizedBox(width: 8),
        Expanded(
          child: Text(text ?? AppLocalizations.of(context).advisoryDisclaimer,
              style: TextStyle(fontSize: 13, color: scheme.onSecondaryContainer)),
        ),
      ]),
    );
  }
}

/// Amber box for stale data / missing lab test warnings (G3, N10).
class WarningList extends StatelessWidget {
  const WarningList({super.key, required this.warnings});
  final List<dynamic> warnings;

  @override
  Widget build(BuildContext context) {
    if (warnings.isEmpty) return const SizedBox.shrink();
    return Column(children: [
      for (final w in warnings)
        Container(
          margin: const EdgeInsets.only(top: 8),
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(
            color: statusAmber.withValues(alpha: 0.15),
            border: Border.all(color: statusAmber),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.warning_amber_rounded, color: statusAmber, size: 20),
            const SizedBox(width: 8),
            Expanded(child: Text('$w')),
          ]),
        ),
    ]);
  }
}

/// Expandable "Why?" list (G9): the inputs and rules behind a recommendation.
class WhySection extends StatelessWidget {
  const WhySection({super.key, required this.reasons});
  final List<dynamic> reasons;

  @override
  Widget build(BuildContext context) {
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      minTileHeight: 48,
      leading: const Icon(Icons.help_outline),
      title: Text(AppLocalizations.of(context).why),
      children: [
        for (final r in reasons)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.chevron_right, size: 18),
            title: Text('$r'),
          ),
      ],
    );
  }
}

/// Section title used on long screens.
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing});
  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(4, 16, 4, 8),
        child: Row(children: [
          Expanded(child: Text(text, style: Theme.of(context).textTheme.titleMedium)),
          ?trailing,
        ]),
      );
}
