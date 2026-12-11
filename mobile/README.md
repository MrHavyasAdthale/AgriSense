# AgriSense mobile app

Flutter app for farmers (spec section 7). See the root README for how to run it.

- State management: Riverpod
- UI: Material 3 (`package:material_ui`), light and dark themes, 48 dp touch targets
- Strings: `lib/l10n/app_{en,te,hi}.arb`; regenerate with `flutter gen-l10n`
- API URL: `--dart-define=API_URL=http://<host>:8000`
