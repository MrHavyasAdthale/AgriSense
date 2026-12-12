import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../../settings.dart';
import 'settings_screen.dart';

/// S1 Onboarding: language, phone with a mock OTP (demo only), farmer and farm name.
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  static const demoOtp = '123456';
  final _phone = TextEditingController();
  final _otp = TextEditingController();
  final _name = TextEditingController();
  final _farm = TextEditingController();
  bool _otpSent = false;
  String? _otpError;

  @override
  void dispose() {
    for (final c in [_phone, _otp, _name, _farm]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final s = ref.watch(settingsProvider);
    final notifier = ref.read(settingsProvider.notifier);
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(20), children: [
          const SizedBox(height: 16),
          Icon(Icons.eco, size: 72, color: Theme.of(context).colorScheme.primary),
          Text(l10n.appTitle, textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineMedium),
          Text(l10n.welcomeTagline, textAlign: TextAlign.center),
          const SizedBox(height: 24),
          Text(l10n.chooseLanguage, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          Wrap(spacing: 8, children: [
            for (final e in languages.entries)
              ChoiceChip(
                label: Text(e.value),
                selected: s.languageCode == e.key,
                onSelected: (_) => notifier.update((s) => s.copyWith(languageCode: e.key)),
              ),
          ]),
          const SizedBox(height: 20),
          TextField(
            controller: _phone,
            keyboardType: TextInputType.phone,
            decoration: InputDecoration(labelText: l10n.phoneNumber, border: const OutlineInputBorder(), prefixText: '+91 '),
          ),
          const SizedBox(height: 8),
          if (!_otpSent)
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(52)),
              onPressed: () => setState(() => _otpSent = true),
              child: Text(l10n.sendOtp),
            )
          else ...[
            Text(l10n.demoOtpHint(demoOtp), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(height: 8),
            TextField(
              controller: _otp,
              keyboardType: TextInputType.number,
              maxLength: 6,
              decoration: InputDecoration(
                labelText: l10n.otp,
                border: const OutlineInputBorder(),
                errorText: _otpError,
                counterText: '',
              ),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _name,
              decoration: InputDecoration(labelText: l10n.yourName, border: const OutlineInputBorder()),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _farm,
              decoration: InputDecoration(labelText: l10n.farmName, border: const OutlineInputBorder()),
            ),
            const SizedBox(height: 16),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(52)),
              onPressed: () {
                if (_otp.text.trim() != demoOtp) {
                  setState(() => _otpError = l10n.wrongOtp);
                  return;
                }
                notifier.update((s) => s.copyWith(
                      onboarded: true,
                      phone: _phone.text.trim(),
                      farmerName: _name.text.trim(),
                      farmName: _farm.text.trim(),
                    ));
              },
              child: Text(l10n.getStarted),
            ),
          ],
        ]),
      ),
    );
  }
}
