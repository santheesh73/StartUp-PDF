import 'dart:typed_data';

enum SignatureType {
  drawn,
  typed,
  image,
}

class VisualSignatureOptions {
  final int pageNumber;
  final double x;
  final double y;
  final double width;
  final double height;
  final SignatureType signatureType;
  final String signerName;
  final List<List<double>>? strokePoints;
  final String? typedText;
  final Uint8List? imageBytes;

  const VisualSignatureOptions({
    this.pageNumber = 1,
    this.x = 72.0,
    this.y = 72.0,
    this.width = 160.0,
    this.height = 60.0,
    this.signatureType = SignatureType.drawn,
    this.signerName = 'Authorized Signer',
    this.strokePoints,
    this.typedText,
    this.imageBytes,
  });
}

class DigitalSignatureInfo {
  final String signatureId;
  final String signerName;
  final String? signingTime;
  final String? reason;
  final String? location;
  final bool isValid;
  final bool isTampered;
  final bool certExpired;
  final String? certSubject;
  final String? certIssuer;
  final List<int> byteRange;
  final int totalFileSize;
  final bool hasPostSignatureModifications;
  final String? error;

  const DigitalSignatureInfo({
    required this.signatureId,
    required this.signerName,
    this.signingTime,
    this.reason,
    this.location,
    required this.isValid,
    required this.isTampered,
    required this.certExpired,
    this.certSubject,
    this.certIssuer,
    required this.byteRange,
    required this.totalFileSize,
    required this.hasPostSignatureModifications,
    this.error,
  });
}

class SignatureInspectionResult {
  final int totalSignatures;
  final List<DigitalSignatureInfo> signatures;
  final bool hasValidSignatures;
  final bool hasTamperedSignatures;
  final bool hasExpiredCertificates;

  const SignatureInspectionResult({
    required this.totalSignatures,
    required this.signatures,
    required this.hasValidSignatures,
    required this.hasTamperedSignatures,
    required this.hasExpiredCertificates,
  });
}
