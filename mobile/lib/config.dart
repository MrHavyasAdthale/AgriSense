/// API base URL. Override at build time:
///   flutter run --dart-define=API_URL=http://192.168.1.20:8000
/// The default reaches the host machine from the Android emulator.
const String apiBaseUrl = String.fromEnvironment(
  'API_URL',
  defaultValue: 'http://10.0.2.2:8000',
);
