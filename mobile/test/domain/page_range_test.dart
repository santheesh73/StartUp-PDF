import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/domain/models/page_range.dart';

void main() {
  group('ValidatedPageRange Domain Tests', () {
    test('Parse single page within bounds', () {
      final res = ValidatedPageRange.parse('3', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(1));
      expect(range.zeroBasedIndices, equals([2]));
      expect(range.oneBasedPageNumbers, equals([3]));
      expect(range.toDisplayString(), equals('3'));
    });

    test('Parse contiguous range', () {
      final res = ValidatedPageRange.parse('2-5', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(4));
      expect(range.zeroBasedIndices, equals([1, 2, 3, 4]));
      expect(range.oneBasedPageNumbers, equals([2, 3, 4, 5]));
      expect(range.toDisplayString(), equals('2-5'));
    });

    test('Parse complex mixed range with deduplication', () {
      final res = ValidatedPageRange.parse('1, 3, 5-7, 2, 6', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.zeroBasedIndices, equals([0, 1, 2, 4, 5, 6]));
      expect(range.oneBasedPageNumbers, equals([1, 2, 3, 5, 6, 7]));
      expect(range.toDisplayString(), equals('1-3, 5-7'));
    });

    test('Parse reversed bounds normalizes to min..max', () {
      final res = ValidatedPageRange.parse('5-2', 10);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.zeroBasedIndices, equals([1, 2, 3, 4]));
      expect(range.toDisplayString(), equals('2-5'));
    });

    test('Keyword "all" selects entire document', () {
      final res = ValidatedPageRange.parse('all', 4);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.count, equals(4));
      expect(range.zeroBasedIndices, equals([0, 1, 2, 3]));
      expect(range.toDisplayString(), equals('1-4'));
    });

    test('Keyword "odd" selects odd pages (1, 3, 5)', () {
      final res = ValidatedPageRange.parse('odd', 5);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.zeroBasedIndices, equals([0, 2, 4]));
      expect(range.oneBasedPageNumbers, equals([1, 3, 5]));
    });

    test('Keyword "even" selects even pages (2, 4)', () {
      final res = ValidatedPageRange.parse('even', 5);
      expect(res.isSuccess, isTrue);
      final range = res.dataOrNull!;
      expect(range.zeroBasedIndices, equals([1, 3]));
      expect(range.oneBasedPageNumbers, equals([2, 4]));
    });

    test('Fails on out of bounds (exceeds total pages)', () {
      final res = ValidatedPageRange.parse('8-12', 10);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull, isA<InvalidInputError>());
      expect(res.errorOrNull?.message, contains('exceeds document page count'));
    });

    test('Fails on 0 or negative page number', () {
      final res = ValidatedPageRange.parse('0', 10);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull, isA<InvalidInputError>());
    });

    test('Fails on invalid syntax', () {
      final res = ValidatedPageRange.parse('invalid-range', 10);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull, isA<InvalidInputError>());
    });

    test('Fails on empty input string', () {
      final res = ValidatedPageRange.parse('   ', 10);
      expect(res.isFailure, isTrue);
      expect(res.errorOrNull, isA<InvalidInputError>());
    });

    test('invert() returns complementary page indices', () {
      final res = ValidatedPageRange.parse('1, 3', 4);
      expect(res.isSuccess, isTrue);
      final inverted = res.dataOrNull!.invert();
      expect(inverted.isSuccess, isTrue);
      expect(inverted.dataOrNull!.oneBasedPageNumbers, equals([2, 4]));
    });

    test('validateForRemoval() rejects deletion of all pages', () {
      final res = ValidatedPageRange.parse('1-4', 4);
      expect(res.isSuccess, isTrue);
      final removalCheck = res.dataOrNull!.validateForRemoval();
      expect(removalCheck.isFailure, isTrue);
      expect(removalCheck.errorOrNull, isA<InvalidInputError>());
      expect(
        removalCheck.errorOrNull?.message,
        contains('Cannot delete all pages'),
      );
    });

    test('validateForRemoval() permits partial deletion', () {
      final res = ValidatedPageRange.parse('1-3', 4);
      expect(res.isSuccess, isTrue);
      final removalCheck = res.dataOrNull!.validateForRemoval();
      expect(removalCheck.isSuccess, isTrue);
    });
  });
}
