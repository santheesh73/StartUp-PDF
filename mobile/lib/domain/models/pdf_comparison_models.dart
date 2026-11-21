enum DiffType {
  equal,
  added,
  removed,
  modified,
}

class TextDiffChunk {
  final DiffType diffType;
  final String? oldText;
  final String? newText;
  final int lineIndex;

  const TextDiffChunk({
    required this.diffType,
    this.oldText,
    this.newText,
    required this.lineIndex,
  });
}

class DimensionDiff {
  final bool hasDimensionChange;
  final double doc1Width;
  final double doc1Height;
  final double doc2Width;
  final double doc2Height;
  final int doc1Rotation;
  final int doc2Rotation;
  final double deltaWidth;
  final double deltaHeight;

  const DimensionDiff({
    required this.hasDimensionChange,
    required this.doc1Width,
    required this.doc1Height,
    required this.doc2Width,
    required this.doc2Height,
    required this.doc1Rotation,
    required this.doc2Rotation,
    required this.deltaWidth,
    required this.deltaHeight,
  });
}

enum PageComparisonStatus {
  identical,
  modified,
  added,
  removed,
}

class PageComparisonResult {
  final int? pageNumberDoc1;
  final int? pageNumberDoc2;
  final PageComparisonStatus status;
  final double similarityPercent;
  final int textDifferencesCount;
  final List<TextDiffChunk> textDiffs;
  final DimensionDiff dimensionDiff;

  const PageComparisonResult({
    this.pageNumberDoc1,
    this.pageNumberDoc2,
    required this.status,
    required this.similarityPercent,
    required this.textDifferencesCount,
    required this.textDiffs,
    required this.dimensionDiff,
  });
}

class DocumentComparisonReport {
  final int doc1PageCount;
  final int doc2PageCount;
  final int identicalPagesCount;
  final int modifiedPagesCount;
  final int addedPagesCount;
  final int removedPagesCount;
  final double overallSimilarityPercent;
  final List<PageComparisonResult> pages;
  final String summary;

  const DocumentComparisonReport({
    required this.doc1PageCount,
    required this.doc2PageCount,
    required this.identicalPagesCount,
    required this.modifiedPagesCount,
    required this.addedPagesCount,
    required this.removedPagesCount,
    required this.overallSimilarityPercent,
    required this.pages,
    required this.summary,
  });
}
