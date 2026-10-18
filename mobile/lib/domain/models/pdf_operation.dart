/// Parameters submitted to request a PDF operation.
class PdfOperationRequest {
  final String operationId;
  final String toolId;
  final List<String> inputFilePaths;
  final String outputDestinationPath;
  final Map<String, dynamic> options;

  const PdfOperationRequest({
    required this.operationId,
    required this.toolId,
    required this.inputFilePaths,
    required this.outputDestinationPath,
    this.options = const {},
  });
}

/// Metadata describing the verified result of a PDF operation.
class PdfOperationResult {
  final String operationId;
  final String outputFilePath;
  final int outputSizeBytes;
  final int pageCount;
  final Duration executionDuration;
  final Map<String, dynamic> metadata;

  const PdfOperationResult({
    required this.operationId,
    required this.outputFilePath,
    required this.outputSizeBytes,
    required this.pageCount,
    required this.executionDuration,
    this.metadata = const {},
  });
}
