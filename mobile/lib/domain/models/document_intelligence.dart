class PageAnalysisModel {
  final int pageNumber;
  final double width;
  final double height;
  final double effectiveWidth;
  final double effectiveHeight;
  final int rotation;
  final bool hasExtractableText;
  final int estimatedCharacters;
  final int estimatedLines;
  final int imageCount;
  final bool hasImages;
  final int annotationCount;
  final int formFieldCount;
  final bool appearsScanned;
  final bool needsOcr;

  const PageAnalysisModel({
    required this.pageNumber,
    required this.width,
    required this.height,
    required this.effectiveWidth,
    required this.effectiveHeight,
    required this.rotation,
    required this.hasExtractableText,
    required this.estimatedCharacters,
    required this.estimatedLines,
    required this.imageCount,
    required this.hasImages,
    required this.annotationCount,
    required this.formFieldCount,
    required this.appearsScanned,
    required this.needsOcr,
  });
}

class ValidationCheckModel {
  final String name;
  final bool passed;
  final String message;

  const ValidationCheckModel({
    required this.name,
    required this.passed,
    required this.message,
  });
}

class DocumentValidationReportModel {
  final bool isValid;
  final int pageCount;
  final int fileSizeBytes;
  final bool isEncrypted;
  final bool hasAcroForm;
  final int formFieldCount;
  final int annotationCount;
  final List<ValidationCheckModel> checks;
  final List<String> errors;
  final List<String> warnings;

  const DocumentValidationReportModel({
    required this.isValid,
    required this.pageCount,
    required this.fileSizeBytes,
    required this.isEncrypted,
    required this.hasAcroForm,
    required this.formFieldCount,
    required this.annotationCount,
    required this.checks,
    required this.errors,
    required this.warnings,
  });
}

class DocumentInspectionModel {
  final String pdfVersion;
  final int fileSizeBytes;
  final int pageCount;
  final bool isEncrypted;
  final Map<String, String?> metadata;
  final List<String> embeddedFonts;
  final int embeddedImageCount;
  final int annotationCount;
  final bool hasAcroForm;
  final bool hasXfa;
  final int formFieldCount;
  final bool hasExtractableText;
  final int scannedPagesCount;
  final bool needsOcr;
  final List<PageAnalysisModel> pages;
  final List<String> warnings;

  const DocumentInspectionModel({
    required this.pdfVersion,
    required this.fileSizeBytes,
    required this.pageCount,
    required this.isEncrypted,
    required this.metadata,
    required this.embeddedFonts,
    required this.embeddedImageCount,
    required this.annotationCount,
    required this.hasAcroForm,
    required this.hasXfa,
    required this.formFieldCount,
    required this.hasExtractableText,
    required this.scannedPagesCount,
    required this.needsOcr,
    required this.pages,
    required this.warnings,
  });
}
