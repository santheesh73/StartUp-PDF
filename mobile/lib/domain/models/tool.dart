enum ToolCategory {
  organize,
  optimize,
  convertToPdf,
  convertFromPdf,
  edit,
  security,
  intelligence,
}

enum ToolStatus {
  planned,
  underEvaluation,
  implemented,
  verified,
  blocked,
  deferred,
}

enum MobileFeasibility {
  offlineFeasible,
  feasibleWithBundle,
  cloudOnly,
  underInvestigation,
}

/// Domain model representing a tool within the Startup-PDF catalog.
class PdfTool {
  final String id;
  final String displayName;
  final ToolCategory category;
  final String description;
  final List<String> inputFormats;
  final String outputFormat;
  final MobileFeasibility mobileFeasibility;
  final ToolStatus status;
  final List<String> candidateEngines;

  const PdfTool({
    required this.id,
    required this.displayName,
    required this.category,
    required this.description,
    required this.inputFormats,
    required this.outputFormat,
    required this.mobileFeasibility,
    required this.status,
    required this.candidateEngines,
  });

  bool get isReadyForUse => status == ToolStatus.implemented || status == ToolStatus.verified;
  bool get isOfflineSupported => mobileFeasibility == MobileFeasibility.offlineFeasible;
}
