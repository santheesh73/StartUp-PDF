enum ToolCategory {
  organize,
  optimize,
  convertToPdf,
  convertFromPdf,
  edit,
  security,
  scan,
  ai,
  // Older name of ai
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

enum ExecutionMode { local, browser, server, hybrid }

enum MobileFeasibility {
  offlineFeasible,
  feasibleWithBundle,
  cloudOnly,
  underInvestigation,
}

/// Domain model representing a tool within the canonical Startup-PDF catalog.
class PdfTool {
  final String id;
  final String _name;
  final String displayName;
  final ToolCategory category;
  final String description;
  final String icon;
  final String _route;
  final List<String> inputFormats;
  final List<String>? _outputFormats;
  final String? _outputFormat;
  final List<ExecutionMode> executionModes;
  final bool requiresNetwork;
  final bool supportsBatch;
  final bool preservesOriginal;
  final MobileFeasibility mobileFeasibility;
  final ToolStatus status;
  final List<String> candidateEngines;

  /// The tool works on the website, but not in the app.
  final bool websiteOnly;

  const PdfTool({
    required this.id,
    this._name = '',
    required this.displayName,
    required this.category,
    required this.description,
    this.icon = 'file',
    this._route = '',
    required this.inputFormats,
    this._outputFormats,
    this._outputFormat,
    this.executionModes = const [ExecutionMode.local],
    this.requiresNetwork = false,
    this.supportsBatch = false,
    this.preservesOriginal = true,
    required this.mobileFeasibility,
    required this.status,
    required this.candidateEngines,
    this.websiteOnly = false,
  });

  String get name => _name.isNotEmpty ? _name : displayName;
  String get route => _route.isNotEmpty ? _route : '/tools/$id';
  List<String> get outputFormats =>
      _outputFormats ??
      (_outputFormat != null ? [_outputFormat] : const ['.pdf']);
  String get outputFormat =>
      outputFormats.isNotEmpty ? outputFormats.first : '.pdf';

  bool get isReadyForUse =>
      status == ToolStatus.available || status == ToolStatus.verified;

  /// Every tool that is ready for use in the app works without a network.
  bool get isOfflineSupported => isReadyForUse;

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
