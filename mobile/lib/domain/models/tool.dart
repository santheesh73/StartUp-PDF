enum ToolCategory {
  organize,
  optimize,
  convertToPdf,
  convertFromPdf,
  edit,
  security,
  scan,
  ai,
  // Backward compatibility alias for phase 1 code
  intelligence,
}

enum ToolStatus {
  planned,
  inDevelopment,
  available,
  temporarilyUnavailable,
  // Legacy alias
  underEvaluation,
  implemented,
  verified,
  blocked,
  deferred,
}

enum ExecutionMode {
  local,
  browser,
  server,
  hybrid,
}

enum MobileFeasibility {
  offlineFeasible,
  feasibleWithBundle,
  cloudOnly,
  underInvestigation,
}

/// Domain model representing a tool within the canonical Startup-PDF catalog.
class PdfTool {
  final String id;
  final String name;
  final String displayName;
  final ToolCategory category;
  final String description;
  final String icon;
  final String route;
  final List<String> inputFormats;
  final List<String> outputFormats;
  final List<ExecutionMode> executionModes;
  final bool requiresNetwork;
  final bool supportsBatch;
  final bool preservesOriginal;
  final MobileFeasibility mobileFeasibility;
  final ToolStatus status;
  final List<String> candidateEngines;

  const PdfTool({
    required this.id,
    this.name = '',
    required this.displayName,
    required this.category,
    required this.description,
    this.icon = 'file',
    this.route = '',
    required this.inputFormats,
    List<String>? outputFormats,
    String? outputFormat,
    this.executionModes = const [ExecutionMode.local],
    this.requiresNetwork = false,
    this.supportsBatch = false,
    this.preservesOriginal = true,
    required this.mobileFeasibility,
    required this.status,
    required this.candidateEngines,
  })  : outputFormats = outputFormats ?? (outputFormat != null ? [outputFormat] : const ['.pdf']),
        name = name.isEmpty ? displayName : name,
        route = route.isEmpty ? '/tools/$id' : route;

  String get outputFormat => outputFormats.isNotEmpty ? outputFormats.first : '.pdf';

  bool get isReadyForUse => status == ToolStatus.available || status == ToolStatus.verified;
  bool get isOfflineSupported =>
      mobileFeasibility == MobileFeasibility.offlineFeasible ||
      executionModes.contains(ExecutionMode.local);

  String get categoryLabel {
    switch (category) {
      case ToolCategory.organize:
        return 'Organize PDF';
      case ToolCategory.optimize:
        return 'Optimize PDF';
      case ToolCategory.convertToPdf:
        return 'Convert to PDF';
      case ToolCategory.convertFromPdf:
        return 'Convert from PDF';
      case ToolCategory.edit:
        return 'Edit PDF';
      case ToolCategory.security:
        return 'Security';
      case ToolCategory.scan:
        return 'Scan & OCR';
      case ToolCategory.ai:
      case ToolCategory.intelligence:
        return 'AI & Language';
    }
  }
}
