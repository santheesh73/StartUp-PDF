import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'app/app.dart';
import 'core/logging/app_logger.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  const logger = AppLogger('Bootstrap');
  logger.info('Initializing Startup-PDF mobile application foundation...');

  runApp(
    const ProviderScope(
      child: StartupPdfApp(),
    ),
  );
}
