import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'data/local_store.dart';
import 'settings.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final stores = await LocalStores.openHive();
  runApp(ProviderScope(
    overrides: [localStoresProvider.overrideWithValue(stores)],
    child: const AgriSenseApp(),
  ));
}
