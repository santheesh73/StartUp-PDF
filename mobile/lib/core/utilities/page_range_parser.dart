import '../errors/app_error.dart';
import '../result/result.dart';
import '../../domain/models/page_range.dart';

/// Robust, production-grade parser and validator for PDF page range expressions.
///
/// Converts user-facing 1-based page numbers and range expressions
/// into validated, 0-based internal page representations.
class PageRangeParser {
  const PageRangeParser._();

  /// Parse a page range expression into a [ValidatedPageRange].
  ///
  /// Supported expressions:
  /// - Single numbers: `"1"`, `" 5 "`
  /// - Contiguous ranges: `"1-5"`, `"8-12"`
  /// - Combinations: `"1-3, 5, 7-10"`
  /// - Keywords: `"all"`, `"odd"`, `"even"`
  /// - Custom order preservation: e.g. `"3, 1, 2"` when [preserveOrder] is `true`.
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
      return ValidatedPageRange.all(totalPages);
    }

    if (lower == 'odd') {
      final oddIndices = <int>[];
      for (int i = 0; i < totalPages; i += 2) {
        oddIndices.add(i);
      }
      return ValidatedPageRange.fromIndices(
        oddIndices,
        totalPages,
        preserveOrder: preserveOrder,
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
      return ValidatedPageRange.fromIndices(
        evenIndices,
        totalPages,
        preserveOrder: preserveOrder,
      );
    }

    final indicesResult = parseToIndices(
      trimmed,
      totalPages,
      preserveOrder: preserveOrder,
    );
    if (indicesResult.isFailure) {
      return Failure(indicesResult.errorOrNull!);
    }

    return ValidatedPageRange.fromIndices(
      indicesResult.dataOrNull!,
      totalPages,
      preserveOrder: preserveOrder,
    );
  }

  /// Parses an expression into an ordered or deduplicated list of 0-based page indices.
  static Result<List<int>, InvalidInputError> parseToIndices(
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
      return Success(List<int>.generate(totalPages, (i) => i));
    }
    if (lower == 'odd') {
      final oddIndices = <int>[];
      for (int i = 0; i < totalPages; i += 2) {
        oddIndices.add(i);
      }
      return Success(oddIndices);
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
      return Success(evenIndices);
    }

    final segments = trimmed.split(RegExp(r'[,;]'));
    final List<int> orderedList = [];
    final Set<int> seen = {};

    for (final rawSegment in segments) {
      final segment = rawSegment.trim();
      if (segment.isEmpty) continue;

      if (segment.contains('-')) {
        final bounds = segment.split('-');
        if (bounds.length != 2 ||
            bounds[0].trim().isEmpty ||
            bounds[1].trim().isEmpty) {
          return Failure(
            InvalidInputError(
              message:
                  'Invalid range syntax "$segment". Expected format like "1-5".',
            ),
          );
        }

        final startPage = int.tryParse(bounds[0].trim());
        final endPage = int.tryParse(bounds[1].trim());

        if (startPage == null || endPage == null) {
          return Failure(
            InvalidInputError(message: 'Invalid numbers in range "$segment".'),
          );
        }

        if (startPage <= 0 || endPage <= 0) {
          return Failure(
            InvalidInputError(
              message: 'Page numbers must be 1 or greater: found "$segment".',
            ),
          );
        }

        if (startPage > totalPages) {
          return Failure(
            InvalidInputError(
              message:
                  'Page $startPage exceeds document page count ($totalPages).',
              details: {'exceededPage': startPage, 'totalPages': totalPages},
            ),
          );
        }

        if (endPage > totalPages) {
          return Failure(
            InvalidInputError(
              message:
                  'Page $endPage exceeds document page count ($totalPages).',
              details: {'exceededPage': endPage, 'totalPages': totalPages},
            ),
          );
        }

        final step = startPage <= endPage ? 1 : -1;
        for (
          int p = startPage;
          step > 0 ? p <= endPage : p >= endPage;
          p += step
        ) {
          final zeroIndex = p - 1;
          if (seen.add(zeroIndex)) {
            orderedList.add(zeroIndex);
          }
        }
      } else {
        final pageNum = int.tryParse(segment);
        if (pageNum == null) {
          return Failure(
            InvalidInputError(message: 'Invalid page number "$segment".'),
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

        final zeroIndex = pageNum - 1;
        if (seen.add(zeroIndex)) {
          orderedList.add(zeroIndex);
        }
      }
    }

    if (orderedList.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'No valid pages found in expression.'),
      );
    }

    if (!preserveOrder) {
      orderedList.sort();
    }

    return Success(orderedList);
  }

  /// Parse multiple distinct page ranges for split operations (e.g. `"1-3, 4-6"` or `"1-2; 3-5"`).
  ///
  /// Returns a list of separate [ValidatedPageRange] objects, one for each sub-range segment.
  static Result<List<ValidatedPageRange>, InvalidInputError>
  parseMultipleRanges(String expression, int totalPages) {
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

    // Split by semicolons first if present, otherwise by commas
    final delimiter = trimmed.contains(';') ? ';' : ',';
    final parts = trimmed
        .split(delimiter)
        .map((s) => s.trim())
        .where((s) => s.isNotEmpty)
        .toList();

    if (parts.isEmpty) {
      return const Failure(
        InvalidInputError(
          message: 'No valid range segments found in expression.',
        ),
      );
    }

    final List<ValidatedPageRange> ranges = [];
    for (final part in parts) {
      final rangeResult = parse(part, totalPages);
      if (rangeResult.isFailure) {
        return Failure(rangeResult.errorOrNull!);
      }
      ranges.add(rangeResult.dataOrNull!);
    }

    return Success(ranges);
  }

  /// Parse and validate an explicit page permutation sequence for Organize/Reorder Pages.
  ///
  /// For a document with [totalPages] pages, the expression must specify every page 1..N
  /// exactly once, e.g. `"3, 1, 2"` for a 3-page document.
  /// Returns a list of 0-based indices in the requested sequence order.
  static Result<List<int>, InvalidInputError> parsePermutation(
    String expression,
    int totalPages,
  ) {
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

    final rawSegments = trimmed
        .split(RegExp(r'[,;]'))
        .map((s) => s.trim())
        .where((s) => s.isNotEmpty)
        .toList();

    if (rawSegments.length != totalPages) {
      return Failure(
        InvalidInputError(
          message:
              'Reordered sequence must contain all $totalPages pages (found ${rawSegments.length}).',
          details: {'expected': totalPages, 'actual': rawSegments.length},
        ),
      );
    }

    final List<int> indices = [];
    final Set<int> seen = {};

    for (final seg in rawSegments) {
      final pageNum = int.tryParse(seg);
      if (pageNum == null) {
        return Failure(
          InvalidInputError(message: 'Invalid page number "$seg".'),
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
            message: 'Page $pageNum exceeds document page count ($totalPages).',
            details: {'exceededPage': pageNum, 'totalPages': totalPages},
          ),
        );
      }
      final zeroIndex = pageNum - 1;
      if (!seen.add(zeroIndex)) {
        return Failure(
          InvalidInputError(
            message:
                'Reordered sequence must contain all $totalPages pages without duplicates (found duplicate page $pageNum).',
            details: {'duplicatePage': pageNum},
          ),
        );
      }
      indices.add(zeroIndex);
    }

    return Success(indices);
  }
}
