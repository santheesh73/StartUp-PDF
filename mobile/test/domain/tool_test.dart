import 'dart:convert';
import 'dart:io';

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
      // A tool that does not work yet does not work offline either
      expect(plannedTool.isOfflineSupported, isFalse);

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
      expect(availableTool.isOfflineSupported, isTrue);
    });

    test('ToolCatalogData contains exactly 33 unique tools', () {
      const tools = ToolCatalogData.allTools;
      expect(tools.length, equals(33));

      final ids = tools.map((t) => t.id).toSet();
      expect(ids.length, equals(33), reason: 'Tool IDs must all be unique');

      // Which tools may be available is decided by the evidence in
      // contracts/verified-tools.json. scripts/validate_catalog.py compares
      // that file and the shared catalog with this list.
      final shared = jsonDecode(
        File('../contracts/tool-catalog.json').readAsStringSync(),
      ) as Map<String, dynamic>;
      for (final entry in shared['tools'] as List<dynamic>) {
        final item = entry as Map<String, dynamic>;
        final expected = (item['platformStatus'] as Map)['mobile'];
        final tool = tools.firstWhere((t) => t.id == item['id']);
        expect(
          tool.isReadyForUse,
          equals(expected == 'available'),
          reason: 'Tool ${tool.id} must match the shared catalog',
        );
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
      expect(
        tools.where((t) => t.category == ToolCategory.organize).length,
        equals(5),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.optimize).length,
        equals(2),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.convertToPdf).length,
        equals(5),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.convertFromPdf).length,
        equals(5),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.edit).length,
        equals(6),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.security).length,
        equals(6),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.scan).length,
        equals(2),
      );
      expect(
        tools.where((t) => t.category == ToolCategory.ai).length,
        equals(2),
      );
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
