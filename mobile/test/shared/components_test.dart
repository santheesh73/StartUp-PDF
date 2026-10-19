import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/app/theme/app_theme.dart';
import 'package:startup_pdf_mobile/domain/models/tool.dart';
import 'package:startup_pdf_mobile/shared/components/app_button.dart';
import 'package:startup_pdf_mobile/shared/components/app_card.dart';
import 'package:startup_pdf_mobile/shared/components/category_pills.dart';
import 'package:startup_pdf_mobile/shared/components/error_view.dart';
import 'package:startup_pdf_mobile/shared/components/processing_progress.dart';
import 'package:startup_pdf_mobile/shared/components/status_badge.dart';
import 'package:startup_pdf_mobile/shared/components/tool_card.dart';

void main() {
  group('Shared Component Widget Tests', () {
    testWidgets('AppButton renders label and responds to taps', (tester) async {
      var tapped = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: AppButton(
              label: 'Merge Files',
              onPressed: () => tapped = true,
            ),
          ),
        ),
      );

      expect(find.text('Merge Files'), findsOneWidget);
      await tester.tap(find.byType(ElevatedButton));
      expect(tapped, isTrue);
    });

    testWidgets('AppCard renders child and padding', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: AppCard(
              child: Text('Card Content'),
            ),
          ),
        ),
      );

      expect(find.text('Card Content'), findsOneWidget);
    });

    testWidgets('ToolCard renders tool metadata and offline badge', (tester) async {
      const tool = PdfTool(
        id: 'merge-pdf',
        displayName: 'Merge PDF',
        category: ToolCategory.organize,
        description: 'Combine multiple documents into one',
        inputFormats: ['.pdf'],
        outputFormat: '.pdf',
        mobileFeasibility: MobileFeasibility.offlineFeasible,
        status: ToolStatus.inDevelopment,
        candidateEngines: ['PDFium'],
      );

      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: ToolCard(tool: tool),
          ),
        ),
      );

      expect(find.text('Merge PDF'), findsOneWidget);
      expect(find.text('Combine multiple documents into one'), findsOneWidget);
      expect(find.text('Offline Local'), findsOneWidget);
    });

    testWidgets('CategoryPills renders categories and handles selection', (tester) async {
      ToolCategory? selected;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: CategoryPills(
              selectedCategory: null,
              onCategorySelected: (cat) => selected = cat,
            ),
          ),
        ),
      );

      expect(find.text('All Tools'), findsOneWidget);
      expect(find.text('Organize'), findsOneWidget);

      await tester.tap(find.text('Organize'));
      expect(selected, equals(ToolCategory.organize));
    });

    testWidgets('StatusBadge renders queued and succeeded states', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                StatusBadge(status: JobStatusType.queued),
                StatusBadge(status: JobStatusType.succeeded),
              ],
            ),
          ),
        ),
      );

      expect(find.text('Queued'), findsOneWidget);
      expect(find.text('Succeeded'), findsOneWidget);
    });

    testWidgets('ProcessingProgress renders percentage and cancel action', (tester) async {
      var cancelled = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ProcessingProgress(
              progress: 0.75,
              stageMessage: 'Flattening form fields...',
              onCancel: () => cancelled = true,
            ),
          ),
        ),
      );

      expect(find.text('75%'), findsOneWidget);
      expect(find.text('Flattening form fields...'), findsOneWidget);

      await tester.tap(find.text('Cancel Operation'));
      expect(cancelled, isTrue);
    });

    testWidgets('ErrorView renders error message and retry button', (tester) async {
      var retried = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ErrorView(
              code: 'INVALID_PAGE_RANGE',
              message: 'Page range exceeds document bounds',
              retryable: true,
              onRetry: () => retried = true,
            ),
          ),
        ),
      );

      expect(find.text('INVALID_PAGE_RANGE'), findsOneWidget);
      expect(find.text('Page range exceeds document bounds'), findsOneWidget);

      await tester.tap(find.text('Try Again'));
      expect(retried, isTrue);
    });
  });
}
