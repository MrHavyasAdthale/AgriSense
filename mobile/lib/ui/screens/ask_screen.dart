import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../l10n/gen/app_localizations.dart';
import '../../providers.dart';
import '../../settings.dart';
import '../widgets/common.dart';

/// Ask AgriSense: short sourced answers from the knowledge base (Phases 4-6).
class AskScreen extends ConsumerStatefulWidget {
  const AskScreen({super.key, this.plotId, this.plotName});
  final String? plotId;
  final String? plotName;

  @override
  ConsumerState<AskScreen> createState() => _AskScreenState();
}

class _AskScreenState extends ConsumerState<AskScreen> {
  final _controller = TextEditingController();
  Map<String, dynamic>? _result;
  bool _busy = false;
  bool _saved = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _result = ref.read(apiClientProvider).lastAnswer();
    _saved = _result != null;
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _ask() async {
    final q = _controller.text.trim();
    if (q.length < 2 || _busy) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final lang = ref.read(settingsProvider).languageCode;
      final res = await ref.read(apiClientProvider).ask(q, plotId: widget.plotId, language: lang);
      setState(() {
        _result = res;
        _saved = false;
      });
    } catch (e) {
      setState(() => _error = AppLocalizations.of(context).askFailed);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(widget.plotName == null ? l10n.askAgriSense : '${l10n.askAgriSense} · ${widget.plotName}')),
      body: Column(children: [
        Expanded(
          child: ListView(padding: const EdgeInsets.all(12), children: [
            if (_result == null && !_busy)
              Padding(
                padding: const EdgeInsets.all(24),
                child: Text(l10n.askHint, textAlign: TextAlign.center),
              ),
            if (_busy) const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator())),
            if (_error != null) WarningList(warnings: [_error]),
            if (_result != null && !_busy) _AnswerView(result: _result!, saved: _saved),
          ]),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(8),
            child: Row(children: [
              Expanded(
                child: TextField(
                  controller: _controller,
                  minLines: 1,
                  maxLines: 3,
                  maxLength: 500,
                  textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _ask(),
                  decoration: InputDecoration(
                    hintText: l10n.askPlaceholder,
                    border: const OutlineInputBorder(),
                    counterText: '',
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                iconSize: 28,
                constraints: const BoxConstraints(minWidth: 56, minHeight: 56),
                onPressed: _busy ? null : _ask,
                icon: const Icon(Icons.send),
                tooltip: l10n.send,
              ),
            ]),
          ),
        ),
      ]),
    );
  }
}

class _AnswerView extends StatelessWidget {
  const _AnswerView({required this.result, required this.saved});
  final Map<String, dynamic> result;
  final bool saved;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final mode = result['mode'] as String?;
    final text = Theme.of(context).textTheme;
    final sources = ((result['sources'] as List?) ?? const []).cast<Map<String, dynamic>>();
    final cited = ((result['cited'] as List?) ?? const []).map((e) => e as int).toSet();
    final chunks = ((result['chunks'] as List?) ?? const []).cast<Map<String, dynamic>>();
    final shown = cited.isEmpty ? sources.take(chunks.isEmpty ? 3 : chunks.length) : sources.where((s) => cited.contains(s['n']));

    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(result['question'] as String? ?? '', style: text.titleMedium),
      if (saved)
        Padding(padding: const EdgeInsets.only(top: 4), child: Text(l10n.lastAnswerSaved, style: text.labelSmall)),
      const SizedBox(height: 8),
      if (mode == 'blocked' || mode == 'banned_chemical')
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: statusRed.withValues(alpha: 0.1),
            border: Border.all(color: statusRed),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.block, color: statusRed),
            const SizedBox(width: 8),
            Expanded(child: Text(result['message'] as String? ?? l10n.askBlocked)),
          ]),
        )
      else if (mode == 'not_found')
        Card(child: ListTile(leading: const Icon(Icons.search_off), title: Text(result['message'] as String? ?? l10n.askNotFound)))
      else if (result['answer'] != null)
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: SelectableText(result['answer'] as String, style: text.bodyLarge),
          ),
        )
      else ...[
        if (result['message'] != null) WarningList(warnings: [result['message']]),
        for (final c in chunks)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Text('[${c['n']}] ${c['text']}', maxLines: 8, overflow: TextOverflow.ellipsis),
            ),
          ),
      ],
      if (result['dose_note'] != null) WarningList(warnings: [result['dose_note']]),
      for (final n in (result['safety_notes'] as List?) ?? const [])
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Row(children: [
            const Icon(Icons.health_and_safety_outlined, size: 18),
            const SizedBox(width: 6),
            Expanded(child: Text('$n')),
          ]),
        ),
      WarningList(warnings: (result['warnings'] as List?) ?? const []),
      if (shown.isNotEmpty) SectionTitle(l10n.sources),
      for (final s in shown)
        Card(
          child: ListTile(
            minTileHeight: 56,
            leading: CircleAvatar(radius: 14, child: Text('${s['n']}', style: const TextStyle(fontSize: 12))),
            title: Text('${s['source']}', maxLines: 2, overflow: TextOverflow.ellipsis),
            subtitle: Row(children: [
              if (s['official'] == true) ...[
                const Icon(Icons.verified, size: 14, color: statusGreen),
                const SizedBox(width: 4),
                Text(l10n.official),
                const SizedBox(width: 8),
              ],
              if (s['organic'] == true) Text(l10n.organic),
            ]),
            trailing: (s['url'] as String?)?.startsWith('http') == true ? const Icon(Icons.open_in_new) : null,
            onTap: (s['url'] as String?)?.startsWith('http') == true
                ? () => launchUrl(Uri.parse(s['url'] as String), mode: LaunchMode.externalApplication)
                : null,
          ),
        ),
      if (mode != 'blocked') AdvisoryLabel(text: result['disclaimer'] as String?),
    ]);
  }
}
