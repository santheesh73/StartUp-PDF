import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/data/local/tool_catalog_data.dart';
import 'package:startup_pdf_mobile/domain/models/tool.dart';

void main() {
  group('PdfTool Domain Model Tests', () {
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

      const verifiedTool = PdfTool(
        id: 'merge-pdf',
        displayName: 'Merge PDF',
        category: ToolCategory.organize,
        description: 'Merge files',
        inputFormats: ['.pdf'],
        outputFormat: '.pdf',
        mobileFeasibility: MobileFeasibility.offlineFeasible,
        status: ToolStatus.verified,
        candidateEngines: ['PDFium'],
      );

      expect(verifiedTool.isReadyForUse, isTrue);
    });

    test('ToolCatalogData contains exactly 33 unique tools', () {
      final tools = ToolCatalogData.allTools;
      expect(tools.length, equals(33));

      final ids = tools.map((t) => t.id).toSet();
      expect(ids.length, equals(33), reason: 'Tool IDs must all be unique');

      // Verify no tool is prematurely marked as verified or implemented in Phase 1
      for (final tool in tools) {
        expect(
          tool.status == ToolStatus.planned || tool.status == ToolStatus.underEvaluation,
          isTrue,
          reason: 'Tool ${tool.id} should be planned or underEvaluation in Phase 1',
        );
      }
    });
  });
}
