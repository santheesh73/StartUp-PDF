import '../../core/errors/app_error.dart';
import '../../core/result/result.dart';

/// Represents a validated, immutable collection of page indices for PDF operations.
/// Public user interfaces display 1-based page numbers.
/// Internal processing operates strictly on 0-based page indices.
class ValidatedPageRange {
  /// Deduplicated, sorted 0-based page indices.
  final List<int> zeroBasedIndices;

  /// The total pages in the source document at the time of validation.
  final int totalPages;

  const ValidatedPageRange._({
    required this.zeroBasedIndices,
    required this.totalPages,
  });

  /// 1-based page numbers for display.
  List<int> get oneBasedPageNumbers =>
      zeroBasedIndices.map((i) => i + 1).toList();

  /// Count of pages in this validated range.
  int get count => zeroBasedIndices.length;

  /// Whether the range is empty.
  bool get isEmpty => zeroBasedIndices.isEmpty;

  /// Whether a specific 0-based index is included.
  bool containsIndex(int zeroBasedIndex) =>
      zeroBasedIndices.contains(zeroBasedIndex);

  /// Formatted display string, e.g. "1-3, 5, 8-10".
  String toDisplayString() {
    if (zeroBasedIndices.isEmpty) return '';
    final pages = oneBasedPageNumbers;
    final List<String> parts = [];
    int start = pages[0];
    int end = pages[0];

    for (int i = 1; i < pages.length; i++) {
      if (pages[i] == end + 1) {
        end = pages[i];
      } else {
        parts.add(start == end ? '$start' : '$start-$end');
        start = end = pages[i];
      }
    }
    parts.add(start == end ? '$start' : '$start-$end');
    return parts.join(', ');
  }

  /// Construct a ValidatedPageRange from explicit 0-based indices.
  static Result<ValidatedPageRange, InvalidInputError> fromIndices(
    List<int> indices,
    int totalPages, {
    bool preserveOrder = false,
  }) {
    if (totalPages <= 0) {
      return const Failure(
        InvalidInputError(
          message: 'Document contains no pages or invalid page count.',
        ),
      );
    }
    if (indices.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'Page selection cannot be empty.'),
      );
    }

    final resolved = <int>[];
    final seen = <int>{};
    for (final index in indices) {
      if (index < 0 || index >= totalPages) {
        return Failure(
          InvalidInputError(
            message:
                'Page index ${index + 1} is out of bounds for a document with $totalPages pages.',
            details: {'invalidPage': index + 1, 'totalPages': totalPages},
          ),
        );
      }
      if (seen.add(index)) {
        resolved.add(index);
      }
    }

    if (!preserveOrder) {
      resolved.sort();
    }

    return Success(
      ValidatedPageRange._(zeroBasedIndices: resolved, totalPages: totalPages),
    );
  }

  /// Construct a ValidatedPageRange with explicit sequence order preserved.
  static Result<ValidatedPageRange, InvalidInputError> sequence(
    List<int> orderedIndices,
    int totalPages,
  ) {
    return fromIndices(orderedIndices, totalPages, preserveOrder: true);
  }

  /// Select all pages in the document.
  static Result<ValidatedPageRange, InvalidInputError> all(int totalPages) {
    if (totalPages <= 0) {
      return const Failure(
        InvalidInputError(
          message: 'Document contains no pages or invalid page count.',
        ),
      );
    }
    final allIndices = List<int>.generate(totalPages, (i) => i);
    return Success(
      ValidatedPageRange._(
        zeroBasedIndices: allIndices,
        totalPages: totalPages,
      ),
    );
  }

  /// Parse a user-entered page range expression.
  /// Supported formats:
  /// - Single pages: "1", "3", "5"
  /// - Ranges: "1-5", "8-12"
  /// - Comma-delimited combinations: "1, 3, 5-8, 10"
  /// - Keywords: "all", "odd", "even"
  static Result<ValidatedPageRange, InvalidInputError> parse(
    String expression,
    int totalPages, {
    bool preserveOrder = false,
  }) {
    if (totalPages <= 0) {
      return const Failure(
        InvalidInputError(
          message: 'Document contains no pages or invalid page count.',
        ),
      );
    }

    final trimmed = expression.trim();
    if (trimmed.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'Page range expression cannot be empty.'),
      );
    }

    final lower = trimmed.toLowerCase();
    if (lower == 'all') {
      return all(totalPages);
    }
    if (lower == 'odd') {
      final oddIndices = <int>[];
      for (int i = 0; i < totalPages; i += 2) {
        oddIndices.add(i);
      }
      return Success(
        ValidatedPageRange._(
          zeroBasedIndices: oddIndices,
          totalPages: totalPages,
        ),
      );
    }
    if (lower == 'even') {
      final evenIndices = <int>[];
      for (int i = 1; i < totalPages; i += 2) {
        evenIndices.add(i);
      }
      if (evenIndices.isEmpty) {
        return const Failure(
          InvalidInputError(
            message: 'Document does not contain any even pages.',
          ),
        );
      }
      return Success(
        ValidatedPageRange._(
          zeroBasedIndices: evenIndices,
          totalPages: totalPages,
        ),
      );
    }

    final segments = trimmed.split(',');
    final Set<int> resolved0Based = {};

    for (final segment in segments) {
      final part = segment.trim();
      if (part.isEmpty) continue;

      if (part.contains('-')) {
        final bounds = part.split('-');
        if (bounds.length != 2) {
          return Failure(
            InvalidInputError(
              message:
                  'Invalid range syntax "$part". Expected format like "1-5".',
            ),
          );
        }

        final startPage = int.tryParse(bounds[0].trim());
        final endPage = int.tryParse(bounds[1].trim());

        if (startPage == null || endPage == null) {
          return Failure(
            InvalidInputError(message: 'Invalid numbers in range "$part".'),
          );
        }

        if (startPage <= 0 || endPage <= 0) {
          return Failure(
            InvalidInputError(
              message: 'Page numbers must be 1 or greater: found "$part".',
            ),
          );
        }

        final minPage = startPage < endPage ? startPage : endPage;
        final maxPage = startPage > endPage ? startPage : endPage;

        if (maxPage > totalPages) {
          return Failure(
            InvalidInputError(
              message:
                  'Page $maxPage exceeds document page count ($totalPages).',
              details: {'exceededPage': maxPage, 'totalPages': totalPages},
            ),
          );
        }

        for (int p = minPage; p <= maxPage; p++) {
          resolved0Based.add(p - 1);
        }
      } else {
        final pageNum = int.tryParse(part);
        if (pageNum == null) {
          return Failure(
            InvalidInputError(message: 'Invalid page number "$part".'),
          );
        }
        if (pageNum <= 0) {
          return Failure(
            InvalidInputError(
              message: 'Page numbers must be 1 or greater: found $pageNum.',
            ),
          );
        }
        if (pageNum > totalPages) {
          return Failure(
            InvalidInputError(
              message:
                  'Page $pageNum exceeds document page count ($totalPages).',
              details: {'exceededPage': pageNum, 'totalPages': totalPages},
            ),
          );
        }
        resolved0Based.add(pageNum - 1);
      }
    }

    if (resolved0Based.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'No valid pages found in expression.'),
      );
    }

    final resolvedList = resolved0Based.toList();
    if (!preserveOrder) {
      resolvedList.sort();
    }
    return Success(
      ValidatedPageRange._(
        zeroBasedIndices: resolvedList,
        totalPages: totalPages,
      ),
    );
  }

  /// Invert range: returns all pages in the document that are NOT in this range.
  Result<ValidatedPageRange, InvalidInputError> invert() {
    final inverted = <int>[];
    for (int i = 0; i < totalPages; i++) {
      if (!zeroBasedIndices.contains(i)) {
        inverted.add(i);
      }
    }
    if (inverted.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'Inverted page range is empty.'),
      );
    }
    return Success(
      ValidatedPageRange._(zeroBasedIndices: inverted, totalPages: totalPages),
    );
  }

  /// Validate page removal: ensures document will have at least 1 remaining page.
  Result<ValidatedPageRange, InvalidInputError> validateForRemoval() {
    if (zeroBasedIndices.length >= totalPages) {
      return Failure(
        InvalidInputError(
          message:
              'Cannot delete all pages in document ($totalPages). At least one page must remain.',
          details: {
            'attemptedToDelete': zeroBasedIndices.length,
            'totalPages': totalPages,
          },
        ),
      );
    }
    return Success(this);
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ValidatedPageRange &&
          totalPages == other.totalPages &&
          _listEquals(zeroBasedIndices, other.zeroBasedIndices);

  @override
  int get hashCode => Object.hash(totalPages, Object.hashAll(zeroBasedIndices));

  static bool _listEquals(List<int> a, List<int> b) {
    if (a.length != b.length) return false;
    for (int i = 0; i < a.length; i++) {
      if (a[i] != b[i]) return false;
    }
    return true;
  }
}
