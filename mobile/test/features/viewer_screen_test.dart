import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/app/theme/app_theme.dart';
import 'package:startup_pdf_mobile/features/viewer/document_viewer_screen.dart';

void main() {
  group('DocumentViewerScreen Widget Tests', () {
    testWidgets('Renders empty state when no document is loaded',
        (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          child: MaterialApp(
            theme: AppTheme.lightTheme,
            home: const DocumentViewerScreen(),
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('PDF Document & Engine'), findsOneWidget);
      expect(find.text('No PDF Document Loaded'), findsOneWidget);
      expect(find.text('Load Sample Document'), findsOneWidget);
    });

    testWidgets(
        'Loading sample fixture displays document metadata and page inspector',
        (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          child: MaterialApp(
            theme: AppTheme.lightTheme,
            home: const DocumentViewerScreen(),
          ),
        ),
      );

      await tester.pumpAndSettle();

      // Tap Load Sample Document within runAsync to allow real file I/O
      await tester.runAsync(() async {
        await tester.tap(find.text('Load Sample Document'));
        await Future<void>.delayed(const Duration(milliseconds: 500));
      });
      await tester.pumpAndSettle();

      // Expect document information to appear
      expect(find.text('Total Pages'), findsOneWidget);
      expect(find.text('3 pages'), findsOneWidget);
      expect(find.text('Page Inspector'), findsOneWidget);
      expect(find.text('Execute Local Offline Tool'), findsOneWidget);
      expect(find.text('Rotate 90°'), findsOneWidget);
      expect(find.text('Extract Pages'), findsOneWidget);
      expect(find.text('Remove Pages'), findsOneWidget);
    });
  });
}
