import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/data/local/tool_catalog_data.dart';
import 'package:startup_pdf_mobile/domain/models/tool.dart';

void main() {
  group('PdfTool Domain Model & Canonical Catalog Tests', () {
    test('PdfTool isReadyForUse logic behaves as intended', () {
      const plannedTool = PdfTool(
        id: 'merge-pdf',
        displayName: 'Merge PDF',
        category: ToolCategory.organize,
        description: 'Merge files',
        inputFormats: ['.pdf'],
        outputFormat: '.pdf',
        mobileFeasibility: MobileFeasibility.offlineFeasible,
        status: ToolStatus.planned,
        candidateEngines: ['PDFium'],
      );

      expect(plannedTool.isReadyForUse, isFalse);
      expect(plannedTool.isOfflineSupported, isTrue);

      const availableTool = PdfTool(
        id: 'merge-pdf',
        displayName: 'Merge PDF',
        category: ToolCategory.organize,
        description: 'Merge files',
        inputFormats: ['.pdf'],
        outputFormat: '.pdf',
        mobileFeasibility: MobileFeasibility.offlineFeasible,
        status: ToolStatus.available,
        candidateEngines: ['PDFium'],
      );

      expect(availableTool.isReadyForUse, isTrue);
    });

    test('ToolCatalogData contains exactly 33 unique tools', () {
      const tools = ToolCatalogData.allTools;
      expect(tools.length, equals(33));

      final ids = tools.map((t) => t.id).toSet();
      expect(ids.length, equals(33), reason: 'Tool IDs must all be unique');

      // Verify implemented tools through Phase 12 are verified/available, and rest remain planned
      const implementedToolIds = {
        // Phase 4 tools
        'merge-pdf',
        'split-pdf',
        'remove-pages',
        'extract-pages',
        'organize-pages',
        'rotate-pdf',
        // Phase 5 tools
        'page-numbers',
        'watermark',
        'watermark-pdf',
        'crop-pdf',
        'jpg-to-pdf',
        'pdf-to-jpg',
        'compress-pdf',
        'scan-to-pdf',
        // Phase 10 tools
        'repair-pdf',
        'unlock-pdf',
        'protect-pdf',
        'redact-pdf',
        'ocr-pdf',
        // Phase 11 tools
        'edit-pdf',
        'pdf-forms',
        // Phase 12 tools
        'sign-pdf',
        'compare-pdf',
      };
      for (final tool in tools) {
        if (implementedToolIds.contains(tool.id)) {
          expect(
            tool.status == ToolStatus.available ||
                tool.status == ToolStatus.verified,
            isTrue,
            reason:
                'Tool ${tool.id} should be marked available/verified in Phase 4/5',
          );
        } else {
          expect(
            tool.status == ToolStatus.planned ||
                tool.status == ToolStatus.inDevelopment ||
                tool.status == ToolStatus.underEvaluation,
            isTrue,
            reason:
                'Unimplemented tool ${tool.id} should not be marked available prior to implementation',
          );
        }
      }
    });

    test('ToolCatalogData covers all 8 canonical product categories', () {
      const tools = ToolCatalogData.allTools;
      final categories = tools.map((t) => t.category).toSet();

      expect(categories.contains(ToolCategory.organize), isTrue);
      expect(categories.contains(ToolCategory.optimize), isTrue);
      expect(categories.contains(ToolCategory.convertToPdf), isTrue);
      expect(categories.contains(ToolCategory.convertFromPdf), isTrue);
      expect(categories.contains(ToolCategory.edit), isTrue);
      expect(categories.contains(ToolCategory.security), isTrue);
      expect(categories.contains(ToolCategory.scan), isTrue);
      expect(categories.contains(ToolCategory.ai), isTrue);

      // Verify tool distribution matches product specifications
      expect(tools.where((t) => t.category == ToolCategory.organize).length,
          equals(5));
      expect(tools.where((t) => t.category == ToolCategory.optimize).length,
          equals(2));
      expect(tools.where((t) => t.category == ToolCategory.convertToPdf).length,
          equals(5));
      expect(
          tools.where((t) => t.category == ToolCategory.convertFromPdf).length,
          equals(5));
      expect(tools.where((t) => t.category == ToolCategory.edit).length,
          equals(6));
      expect(tools.where((t) => t.category == ToolCategory.security).length,
          equals(6));
      expect(tools.where((t) => t.category == ToolCategory.scan).length,
          equals(2));
      expect(
          tools.where((t) => t.category == ToolCategory.ai).length, equals(2));
    });

    test('Tool routes are unique and formatted correctly', () {
      const tools = ToolCatalogData.allTools;
      final routes = tools.map((t) => t.route).toSet();
      expect(routes.length, equals(33));

      for (final tool in tools) {
        expect(tool.route.startsWith('/tools/'), isTrue);
      }
    });
  });
}
