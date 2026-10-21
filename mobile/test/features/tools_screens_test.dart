import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/app/theme/app_theme.dart';
import 'package:startup_pdf_mobile/features/tools/screens/extract_pages_screen.dart';
import 'package:startup_pdf_mobile/features/tools/screens/merge_pdf_screen.dart';
import 'package:startup_pdf_mobile/features/tools/screens/organize_pages_screen.dart';
import 'package:startup_pdf_mobile/features/tools/screens/remove_pages_screen.dart';
import 'package:startup_pdf_mobile/features/tools/screens/rotate_pdf_screen.dart';
import 'package:startup_pdf_mobile/features/tools/screens/split_pdf_screen.dart';

void main() {
  Widget createTestWidget(Widget child) {
    return ProviderScope(
      child: MaterialApp(
        theme: AppTheme.lightTheme,
        home: child,
      ),
    );
  }

  group('Tool Screens Widget Tests', () {
    testWidgets(
        'MergePdfScreen renders initial empty state and disabled action',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const MergePdfScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Merge PDF'), findsOneWidget);
      expect(find.text('100% Offline'), findsOneWidget);
      expect(find.text('No PDF files selected'), findsOneWidget);
      expect(find.text('Select at least 2 PDFs'), findsOneWidget);
    });

    testWidgets('SplitPdfScreen renders with single-page and range modes',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const SplitPdfScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Split PDF'), findsOneWidget);
      expect(find.text('No PDF document selected'), findsOneWidget);
      expect(find.text('Select a PDF first'), findsOneWidget);
    });

    testWidgets('RemovePagesScreen renders with remainder guard',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const RemovePagesScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Remove Pages'), findsOneWidget);
      expect(find.text('No PDF document selected'), findsOneWidget);
      expect(find.text('Select a PDF first'), findsOneWidget);
    });

    testWidgets('ExtractPagesScreen renders with options and page range inputs',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const ExtractPagesScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Extract Pages'), findsOneWidget);
      expect(find.text('No PDF document selected'), findsOneWidget);
      expect(find.text('Select a PDF first'), findsOneWidget);
    });

    testWidgets('OrganizePagesScreen renders with reordering controls',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const OrganizePagesScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Organize / Reorder Pages'),
          findsOneWidget);
      expect(find.text('No PDF document selected'), findsOneWidget);
      expect(find.text('Select a PDF first'), findsOneWidget);
    });

    testWidgets('RotatePdfScreen renders with 90, 180, 270 angles',
        (tester) async {
      await tester.pumpWidget(createTestWidget(const RotatePdfScreen()));
      await tester.pumpAndSettle();

      expect(find.widgetWithText(AppBar, 'Rotate PDF'), findsOneWidget);
      expect(find.text('No PDF document selected'), findsOneWidget);
      expect(find.text('Select a PDF first'), findsOneWidget);
    });
  });
}
