import 'dart:convert';
import 'dart:typed_data';

import '../../../domain/models/pdf_security_models.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';
import 'pdf_signature_service.dart';

class PdfSecurityService {
  const PdfSecurityService();

  /// Comprehensive document security, /P permissions bitmask, and active content audit.
  DocumentSecurityReport inspectSecurity(
      ParsedPdfDocument doc, Uint8List rawBytes) {
    // 1. Encryption & Permissions
    bool isEncrypted = doc.isEncrypted;
    String? encryptionAlgorithm;
    int? keyLength;
    int rawPermissions = -1;

    // Check trailer /Encrypt
    final trailerDict = doc.trailer;
    final encryptObj = doc.resolve(trailerDict.get('Encrypt'));
    if (encryptObj is PdfDictionary) {
      isEncrypted = true;
      final filter = doc.resolve(encryptObj.get('Filter'));
      final v = doc.resolve(encryptObj.get('V'));
      final r = doc.resolve(encryptObj.get('R'));
      final p = doc.resolve(encryptObj.get('P'));
      final length = doc.resolve(encryptObj.get('Length'));

      if (p is PdfNumber) {
        rawPermissions = p.value.toInt();
      }

      if (length is PdfNumber) {
        keyLength = length.value.toInt();
      }

      final vInt = v is PdfNumber ? v.value.toInt() : 1;
      final rInt = r is PdfNumber ? r.value.toInt() : 2;

      if (vInt == 5 || rInt == 5 || rInt == 6) {
        encryptionAlgorithm = 'AES-256 (Revision $rInt)';
        keyLength ??= 256;
      } else if (vInt == 4 || rInt == 4) {
        encryptionAlgorithm = 'AES-128 / RC4 (Revision 4)';
        keyLength ??= 128;
      } else if (vInt == 2 || rInt == 3) {
        encryptionAlgorithm = 'RC4-128 (Revision 3)';
        keyLength ??= 128;
      } else {
        encryptionAlgorithm = 'Standard Password Encryption (V$vInt R$rInt)';
        keyLength ??= 40;
      }
    }

    final permissions = DecodedPermissions.fromInt(rawPermissions);

    // 2. Active Content Discovery (strictly static detection without script execution)
    final rawText = latin1.decode(rawBytes, allowInvalid: true);

    // JavaScript
    final jsMatches = RegExp(r'/JavaScript|/JS\b').allMatches(rawText);
    final hasJavascript = jsMatches.isNotEmpty;
    final javascriptCount = jsMatches.length;

    // Launch Actions
    final launchMatches = RegExp(r'/Launch\b').allMatches(rawText);
    final hasLaunchActions = launchMatches.isNotEmpty;
    final launchActionCount = launchMatches.length;

    // Embedded Files
    final efMatches = RegExp(r'/EmbeddedFiles|/EF\b').allMatches(rawText);
    final hasEmbeddedFiles = efMatches.isNotEmpty;
    final embeddedFileCount = efMatches.length;

    // External URIs
    final uriMatches =
        RegExp(r'/URI\s*\((https?://[^\)]+)\)').allMatches(rawText);
    final externalUris = <String>[];
    for (final m in uriMatches) {
      final u = m.group(1);
      if (u != null && !externalUris.contains(u)) {
        externalUris.add(u);
      }
    }
    final hasExternalUris =
        externalUris.isNotEmpty || RegExp(r'/URI\b').hasMatch(rawText);
    final externalUriCount = externalUris.isNotEmpty
        ? externalUris.length
        : (RegExp(r'/URI\b').allMatches(rawText).length);

    // OpenAction
    final hasOpenAction = RegExp(r'/OpenAction\b').hasMatch(rawText);

    final activeContent = ActiveContentIndicators(
      hasJavascript: hasJavascript,
      javascriptActionCount: javascriptCount,
      hasLaunchActions: hasLaunchActions,
      launchActionCount: launchActionCount,
      hasEmbeddedFiles: hasEmbeddedFiles,
      embeddedFileCount: embeddedFileCount,
      hasExternalUris: hasExternalUris,
      externalUriCount: externalUriCount,
      externalUris: externalUris,
      hasOpenAction: hasOpenAction,
    );

    // 3. Digital Signatures Inspection
    final signatureReport =
        const PdfSignatureService().inspectSignatures(doc, rawBytes.length);

    // 4. Objective Risk Scoring
    final risks = <SecurityRiskIndicator>[];

    if (hasLaunchActions) {
      risks.add(
        const SecurityRiskIndicator(
          severity: SecurityRiskSeverity.high,
          title: 'Launch Action Present',
          description:
              'Document contains /Launch actions capable of executing external binaries or shell commands.',
        ),
      );
    }

    if (hasJavascript) {
      risks.add(
        SecurityRiskIndicator(
          severity: SecurityRiskSeverity.medium,
          title: 'Active JavaScript Scripting',
          description:
              'Document contains $javascriptCount embedded JavaScript action(s).',
        ),
      );
    }

    if (signatureReport.hasTamperedSignatures) {
      risks.add(
        const SecurityRiskIndicator(
          severity: SecurityRiskSeverity.high,
          title: 'Digital Signature Integrity Mismatch',
          description:
              'One or more PDF signature dictionaries failed ByteRange verification.',
        ),
      );
    }

    if (hasEmbeddedFiles) {
      risks.add(
        SecurityRiskIndicator(
          severity: SecurityRiskSeverity.low,
          title: 'Embedded File Attachments',
          description:
              'Document contains $embeddedFileCount embedded attachment stream(s).',
        ),
      );
    }

    if (hasExternalUris) {
      risks.add(
        SecurityRiskIndicator(
          severity: SecurityRiskSeverity.info,
          title: 'External Web Hyperlinks',
          description:
              'Document contains $externalUriCount external web hyperlink reference(s).',
        ),
      );
    }

    if (isEncrypted && !permissions.canCopy) {
      risks.add(
        const SecurityRiskIndicator(
          severity: SecurityRiskSeverity.info,
          title: 'Content Extraction Restricted',
          description:
              'Owner password restricts text and image copying (/P bitmask).',
        ),
      );
    }

    final isSafeVerdict = !hasLaunchActions &&
        !hasJavascript &&
        !signatureReport.hasTamperedSignatures;

    String summary;
    if (isSafeVerdict) {
      summary = isEncrypted
          ? 'Encrypted document with clean structural profile and no executable active content.'
          : 'Standard PDF document with clean structural profile and no active risk indicators.';
    } else {
      summary =
          'Document contains active executable structures or integrity anomalies that require caution.';
    }

    return DocumentSecurityReport(
      isEncrypted: isEncrypted,
      encryptionAlgorithm: encryptionAlgorithm,
      keyLengthBits: keyLength,
      permissions: permissions,
      totalSignatures: signatureReport.totalSignatures,
      signatures: signatureReport.signatures,
      activeContent: activeContent,
      riskIndicators: risks,
      isSafeVerdict: isSafeVerdict,
      summary: summary,
    );
  }
}
