import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'app/app.dart';
import 'features/documents/document_providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final container = ProviderContainer();
  try {
    await container.read(documentFilesProvider).clearOldFiles();
  } catch (_) {
    // Old files are tried again at the next start
  }
  runApp(
    UncontrolledProviderScope(
      container: container,
      child: const StartupPdfApp(),
    ),
  );
}
