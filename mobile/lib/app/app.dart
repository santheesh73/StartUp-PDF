import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../features/documents/document_providers.dart';
import '../features/tools/widgets/tool_workflow_scaffold.dart';
import 'router/app_router.dart';
import 'theme/app_theme.dart';

class StartupPdfApp extends ConsumerStatefulWidget {
  const StartupPdfApp({super.key});

  @override
  ConsumerState<StartupPdfApp> createState() => _StartupPdfAppState();
}

class _StartupPdfAppState extends ConsumerState<StartupPdfApp> {
  final _router = createRouter();

  @override
  void initState() {
    super.initState();
    // A file from another app opens in the viewer. Several files can be merged.
    ref.read(documentFilesProvider).onReceived((paths) {
      if (paths.length == 1) {
        unawaited(_router.push(viewerLocation(paths.single)));
      } else {
        ref.read(waitingFilesProvider.notifier).state = paths;
        unawaited(_router.push('/tools/merge-pdf'));
      }
    });
  }

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'Startup-PDF',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      darkTheme: AppTheme.darkTheme,
      themeMode: ThemeMode.system,
      routerConfig: _router,
    );
  }
}
