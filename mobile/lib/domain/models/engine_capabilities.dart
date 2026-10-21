/// Individual technical capabilities supported by a PDF engine.
enum EngineCapability {
  /// Ability to open, parse, inspect metadata, and retrieve page counts.
  inspection,

  /// Ability to rasterize PDF pages to visual bitmap images.
  rendering,

  /// Ability to combine multiple documents into a single PDF.
  merge,

  /// Ability to split a document by page ranges.
  split,

  /// Ability to extract selected pages into a new PDF document.
  extractPages,

  /// Ability to delete selected pages while keeping remaining pages intact.
  removePages,

  /// Ability to rotate page orientation (90, 180, 270 degrees).
  rotatePages,

  /// Ability to reorder, permute, and rearrange pages in a PDF document.
  organizePages,

  /// Ability to detect password-encrypted PDF files honestly.
  encryptionDetection,

  /// Ability to unlock and decrypt password-protected files.
  passwordDecryption,

  /// Ability to parse, inspect, and validate generated output PDF integrity.
  outputValidation,
}

/// Comprehensive report of engine capabilities and supported tool IDs.
class EngineCapabilityReport {
  final String engineName;
  final Set<EngineCapability> supportedCapabilities;
  final Set<String> supportedToolIds;
  final Map<String, String> unsupportedReasons;

  const EngineCapabilityReport({
    required this.engineName,
    required this.supportedCapabilities,
    required this.supportedToolIds,
    this.unsupportedReasons = const {},
  });

  bool supportsTool(String toolId) => supportedToolIds.contains(toolId);

  bool supportsCapability(EngineCapability capability) =>
      supportedCapabilities.contains(capability);

  String? unsupportedReason(String toolId) {
    if (supportedToolIds.contains(toolId)) return null;
    return unsupportedReasons[toolId] ??
        'Tool $toolId is not supported by the active mobile engine ($engineName).';
  }
}
