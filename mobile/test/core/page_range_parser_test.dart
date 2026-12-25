import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/core/utilities/page_range_parser.dart';

void main() {
  group('PageRangeParser Unit Tests', () {
    test('parses single page within bounds', () {
      final res = PageRangeParser.parse('3', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(1));
      expect(range.zeroBasedIndices, equals([2]));
      expect(range.oneBasedPageNumbers, equals([3]));
    });

    test('parses contiguous range', () {
      final res = PageRangeParser.parse('2-5', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(4));
      expect(range.zeroBasedIndices, equals([1, 2, 3, 4]));
      expect(range.oneBasedPageNumbers, equals([2, 3, 4, 5]));
      expect(range.toDisplayString(), equals('2-5'));
    });

    test('parses mixed combinations with commas and semicolons', () {
      final res = PageRangeParser.parse('1-3, 5; 7-9', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.zeroBasedIndices, equals([0, 1, 2, 4, 6, 7, 8]));
      expect(range.oneBasedPageNumbers, equals([1, 2, 3, 5, 7, 8, 9]));
    });

    test('keyword "all" selects all pages', () {
      final res = PageRangeParser.parse('all', 5);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(5));
      expect(range.zeroBasedIndices, equals([0, 1, 2, 3, 4]));
    });

    test('keyword "odd" selects odd pages', () {
      final res = PageRangeParser.parse('odd', 5);
      expect(res.isSuccess, isTrue);
      expect(res.dataOrNull!.oneBasedPageNumbers, equals([1, 3, 5]));
    });

    test('keyword "even" selects even pages', () {
      final res = PageRangeParser.parse('even', 5);
      expect(res.isSuccess, isTrue);
      expect(res.dataOrNull!.oneBasedPageNumbers, equals([2, 4]));
    });

    test('keyword "even" fails on single-page document', () {
      final res = PageRangeParser.parse('even', 1);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull, isA<InvalidInputError>());
      expect(
        res.errorOrNull?.message,
        contains('does not contain any even pages'),
      );
    });

    test('preserves user custom sequence when preserveOrder is true', () {
      final res = PageRangeParser.parse('3, 1, 2', 5, preserveOrder: true);
      expect(res.isSuccess, isTrue);
      expect(res.dataOrNull!.zeroBasedIndices, equals([2, 0, 1]));
      expect(res.dataOrNull!.oneBasedPageNumbers, equals([3, 1, 2]));
    });

    test('fails when start or end page exceeds document totalPages', () {
      final res1 = PageRangeParser.parse('12', 10);
      expect(res1.isFailure, isTrue);
      expect(
        res1.errorOrNull?.message,
        contains('exceeds document page count'),
      );

      final res2 = PageRangeParser.parse('1-15', 10);
      expect(res2.isFailure, isTrue);
      expect(
        res2.errorOrNull?.message,
        contains('exceeds document page count'),
      );
    });

    test('fails on zero or negative page number', () {
      final res = PageRangeParser.parse('0-4', 5);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull?.message, contains('must be 1 or greater'));
    });

    test('fails on empty or whitespace string', () {
      final res = PageRangeParser.parse('   ', 5);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull?.message, contains('cannot be empty'));
    });

    test('fails on invalid document page count (<= 0)', () {
      final res = PageRangeParser.parse('1-3', 0);
      expect(res.isFailure, isTrue);
      expect(
        res.errorOrNull?.message,
        contains('no pages or invalid page count'),
      );
    });

    test('fails on malformed syntax like 1-2-3 or 1-', () {
      final res1 = PageRangeParser.parse('1-2-3', 5);
      expect(res1.isFailure, isTrue);

      final res2 = PageRangeParser.parse('1-', 5);
      expect(res2.isFailure, isTrue);

      final res3 = PageRangeParser.parse('abc', 5);
      expect(res3.isFailure, isTrue);
    });

    test('parseMultipleRanges divides comma/semicolon delimited ranges', () {
      final res = PageRangeParser.parseMultipleRanges('1-3, 4-6', 6);
      expect(res.isSuccess, isTrue);
      final ranges = res.dataOrNull!;
      expect(ranges.length, equals(2));
      expect(ranges[0].oneBasedPageNumbers, equals([1, 2, 3]));
      expect(ranges[1].oneBasedPageNumbers, equals([4, 5, 6]));
    });

    test('parseMultipleRanges handles semicolon delimited groups', () {
      final res = PageRangeParser.parseMultipleRanges('1-2; 3-4; 5', 5);
      expect(res.isSuccess, isTrue);
      final ranges = res.dataOrNull!;
      expect(ranges.length, equals(3));
      expect(ranges[0].oneBasedPageNumbers, equals([1, 2]));
      expect(ranges[1].oneBasedPageNumbers, equals([3, 4]));
      expect(ranges[2].oneBasedPageNumbers, equals([5]));
    });

    test('parsePermutation validates complete valid permutation', () {
      final res = PageRangeParser.parsePermutation('3, 1, 2', 3);
      expect(res.isSuccess, isTrue);
      expect(res.dataOrNull!, equals([2, 0, 1]));
    });

    test('parsePermutation rejects missing pages', () {
      final res = PageRangeParser.parsePermutation('1, 2', 3);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull?.message, contains('must contain all 3 pages'));
    });

    test('parsePermutation rejects duplicate pages', () {
      final res = PageRangeParser.parsePermutation('1, 1, 2', 3);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull?.message, contains('duplicate'));
    });

    test('parsePermutation rejects expressions with duplicate numbers and extra tokens', () {
      final res = PageRangeParser.parsePermutation('1, 1, 2, 3', 3);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull?.message, contains('must contain all 3 pages'));
    });

    test('parseToIndices correctly handles all, odd, and even keywords', () {
      final allRes = PageRangeParser.parseToIndices('all', 4);
      expect(allRes.isSuccess, isTrue);
      expect(allRes.dataOrNull!, equals([0, 1, 2, 3]));

      final oddRes = PageRangeParser.parseToIndices('odd', 5);
      expect(oddRes.isSuccess, isTrue);
      expect(oddRes.dataOrNull!, equals([0, 2, 4]));

      final evenRes = PageRangeParser.parseToIndices('even', 5);
      expect(evenRes.isSuccess, isTrue);
      expect(evenRes.dataOrNull!, equals([1, 3]));
    });
  });
}
