import 'pdf_signature_models.dart';

class DecodedPermissions {
  final int rawValue;
  final bool canPrint;
  final bool canModify;
  final bool canCopy;
  final bool canAnnotate;
  final bool canFillForms;
  final bool canExtractAccessibility;
  final bool canAssemble;
  final bool canPrintHighQuality;

  const DecodedPermissions({
    required this.rawValue,
    required this.canPrint,
    required this.canModify,
    required this.canCopy,
    required this.canAnnotate,
    required this.canFillForms,
    required this.canExtractAccessibility,
    required this.canAssemble,
    required this.canPrintHighQuality,
  });

  /// Decodes 32-bit permissions integer according to ISO 32000-1 §7.6.3.2 Table 22.
  factory DecodedPermissions.fromInt(int p) {
    return DecodedPermissions(
      rawValue: p,
      canPrint: (p & 4) != 0,
      canModify: (p & 8) != 0,
      canCopy: (p & 16) != 0,
      canAnnotate: (p & 32) != 0,
      canFillForms: (p & 256) != 0,
      canExtractAccessibility: (p & 512) != 0,
      canAssemble: (p & 1024) != 0,
      canPrintHighQuality: (p & 2048) != 0 || (p & 4096) != 0,
    );
  }
}

class ActiveContentIndicators {
  final bool hasJavascript;
  final int javascriptActionCount;
  final bool hasLaunchActions;
  final int launchActionCount;
  final bool hasEmbeddedFiles;
  final int embeddedFileCount;
  final bool hasExternalUris;
  final int externalUriCount;
  final List<String> externalUris;
  final bool hasOpenAction;

  const ActiveContentIndicators({
    required this.hasJavascript,
    required this.javascriptActionCount,
    required this.hasLaunchActions,
    required this.launchActionCount,
    required this.hasEmbeddedFiles,
    required this.embeddedFileCount,
    required this.hasExternalUris,
    required this.externalUriCount,
    required this.externalUris,
    required this.hasOpenAction,
  });
}

enum SecurityRiskSeverity {
  high,
  medium,
  low,
  info,
}

class SecurityRiskIndicator {
  final SecurityRiskSeverity severity;
  final String title;
  final String description;

  const SecurityRiskIndicator({
    required this.severity,
    required this.title,
    required this.description,
  });
}

class DocumentSecurityReport {
  final bool isEncrypted;
  final String? encryptionAlgorithm;
  final int? keyLengthBits;
  final DecodedPermissions permissions;
  final int totalSignatures;
  final List<DigitalSignatureInfo> signatures;
  final ActiveContentIndicators activeContent;
  final List<SecurityRiskIndicator> riskIndicators;
  final bool isSafeVerdict;
  final String summary;

  const DocumentSecurityReport({
    required this.isEncrypted,
    this.encryptionAlgorithm,
    this.keyLengthBits,
    required this.permissions,
    required this.totalSignatures,
    required this.signatures,
    required this.activeContent,
    required this.riskIndicators,
    required this.isSafeVerdict,
    required this.summary,
  });
}
