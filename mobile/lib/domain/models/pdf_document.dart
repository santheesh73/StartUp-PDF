/// Reference pointing to a PDF document file on the local filesystem.
class PdfDocumentReference {
  final String filePath;
  final String fileName;
  final int fileSizeBytes;
  final DateTime? lastModified;
  final bool isTemporaryWorkingCopy;

  const PdfDocumentReference({
    required this.filePath,
    required this.fileName,
    required this.fileSizeBytes,
    this.lastModified,
    this.isTemporaryWorkingCopy = false,
  });

  String get formattedFileSize {
    if (fileSizeBytes < 1024) {
      return '$fileSizeBytes B';
    } else if (fileSizeBytes < 1024 * 1024) {
      final kb = (fileSizeBytes / 1024).toStringAsFixed(1);
      return '$kb KB';
    } else {
      final mb = (fileSizeBytes / (1024 * 1024)).toStringAsFixed(2);
      return '$mb MB';
    }
  }

  @override
  String toString() => 'PdfDocumentReference($fileName, $formattedFileSize)';
}

/// Extracted ISO 32000 metadata properties from a PDF document.
class PdfDocumentMetadata {
  final String? title;
  final String? author;
  final String? subject;
  final String? keywords;
  final String? creator;
  final String? producer;
  final DateTime? creationDate;
  final DateTime? modificationDate;
  final String pdfVersion;
  final bool isEncrypted;
  final Map<String, String> customProperties;

  const PdfDocumentMetadata({
    this.title,
    this.author,
    this.subject,
    this.keywords,
    this.creator,
    this.producer,
    this.creationDate,
    this.modificationDate,
    this.pdfVersion = '1.7',
    this.isEncrypted = false,
    this.customProperties = const {},
  });

  bool get hasContentMetadata =>
      (title != null && title!.isNotEmpty) ||
      (author != null && author!.isNotEmpty) ||
      (subject != null && subject!.isNotEmpty);

  static const empty = PdfDocumentMetadata();
}

/// Page dimensions, boundary boxes, and orientation geometry.
class PdfPageGeometry {
  final int pageIndex;
  final double width;
  final double height;
  final int rotation;

  const PdfPageGeometry({
    required this.pageIndex,
    required this.width,
    required this.height,
    this.rotation = 0,
  });

  int get pageNumber => pageIndex + 1;
  bool get isPortrait => height >= width;
  bool get isLandscape => width > height;

  /// Effective display width after applying page rotation.
  double get effectiveWidth =>
      (rotation == 90 || rotation == 270) ? height : width;

  /// Effective display height after applying page rotation.
  double get effectiveHeight =>
      (rotation == 90 || rotation == 270) ? width : height;

  @override
  String toString() =>
      'Page $pageNumber: ${width.toStringAsFixed(1)}x${height.toStringAsFixed(1)} pt ($rotation°)';
}

/// Comprehensive document structure, metadata, and page count.
class PdfDocumentInfo {
  final PdfDocumentReference reference;
  final PdfDocumentMetadata metadata;
  final int pageCount;
  final List<PdfPageGeometry> pages;

  const PdfDocumentInfo({
    required this.reference,
    required this.metadata,
    required this.pageCount,
    this.pages = const [],
  });

  PdfPageGeometry? pageAt(int zeroBasedIndex) {
    if (zeroBasedIndex >= 0 && zeroBasedIndex < pages.length) {
      return pages[zeroBasedIndex];
    }
    return null;
  }
}
