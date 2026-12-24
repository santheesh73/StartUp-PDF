import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/utilities/page_range_parser.dart';
import 'package:startup_pdf_mobile/data/local/tool_catalog_data.dart';

void main() {
  group('Cross-Platform Parity & Behavioral Contracts Tests', () {
    test('Mobile tool catalog exactly matches 33 canonical tool IDs', () {
      const tools = ToolCatalogData.allTools;
      expect(tools.length, equals(33));

      final ids = tools.map((t) => t.id).toSet();
      expect(ids.length, equals(33));

      // Key cross-platform parity tools
      expect(ids.contains('rotate-pdf'), isTrue);
      expect(ids.contains('organize-pages'), isTrue);
      expect(ids.contains('remove-pages'), isTrue);
      expect(ids.contains('extract-pages'), isTrue);
      expect(ids.contains('merge-pdf'), isTrue);
      expect(ids.contains('split-pdf'), isTrue);
    });

    test('PageRangeParser keyword parity ("all", "odd", "even")', () {
      const totalPages = 5;

      // 'all'
      final allIndices = PageRangeParser.parseToIndices('all', totalPages);
      expect(allIndices.isSuccess, isTrue);
      expect(allIndices.dataOrNull, equals([0, 1, 2, 3, 4]));

      // 'odd' (1-based: 1, 3, 5 -> 0-based: 0, 2, 4)
      final oddIndices = PageRangeParser.parseToIndices('odd', totalPages);
      expect(oddIndices.isSuccess, isTrue);
      expect(oddIndices.dataOrNull, equals([0, 2, 4]));

      // 'even' (1-based: 2, 4 -> 0-based: 1, 3)
      final evenIndices = PageRangeParser.parseToIndices('even', totalPages);
      expect(evenIndices.isSuccess, isTrue);
      expect(evenIndices.dataOrNull, equals([1, 3]));
    });

    test('PageRangeParser mixed delimiter and range expression parity', () {
      const totalPages = 6;
      // "1, 3-4; 5" -> 1-based: [1, 3, 4, 5] -> 0-based: [0, 2, 3, 4]
      final indices = PageRangeParser.parseToIndices('1, 3-4; 5', totalPages);
      expect(indices.isSuccess, isTrue);
      expect(indices.dataOrNull, equals([0, 2, 3, 4]));
    });

    test('PageRangeParser permutation validation for organize-pages', () {
      const totalPages = 3;
      // User specifies 1-based "3, 1, 2", internal adapter receives 0-based [2, 0, 1]
      final permResult = PageRangeParser.parsePermutation(
        '3, 1, 2',
        totalPages,
      );
      expect(permResult.isSuccess, isTrue);
      expect(permResult.dataOrNull, equals([2, 0, 1]));

      // Duplicate rejection
      final dupResult = PageRangeParser.parsePermutation('1, 1, 2', totalPages);
      expect(dupResult.isFailure, isTrue);

      // Incomplete sequence rejection
      final incompleteResult = PageRangeParser.parsePermutation(
        '2, 1',
        totalPages,
      );
      expect(incompleteResult.isFailure, isTrue);
    });
  });
}
