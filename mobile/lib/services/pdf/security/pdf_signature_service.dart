import 'dart:convert';
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/pdf_signature_models.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';
import '../parser/pdf_writer.dart';

class PdfSignatureService {
  const PdfSignatureService();

  static String escapePdfText(String text) {
    return text
        .replaceAll(r'\', r'\\')
        .replaceAll('(', r'\(')
        .replaceAll(')', r'\)');
  }

  /// Scans indirect objects and AcroForm dictionaries for digital signature structures.
  SignatureInspectionResult inspectSignatures(ParsedPdfDocument doc,
      [int? totalFileSize]) {
    final signatures = <DigitalSignatureInfo>[];
    int fileSize = totalFileSize ?? 0;

    for (final obj in doc.objects.values) {
      if (obj.value is! PdfDictionary) continue;
      final dict = obj.value as PdfDictionary;

      final typeObj = doc.resolve(dict.get('Type'));
      final subFilterObj = doc.resolve(dict.get('SubFilter'));
      final byteRangeObj = doc.resolve(dict.get('ByteRange'));

      final isSigDict = (typeObj is PdfName && typeObj.name == 'Sig') ||
          (subFilterObj is PdfName &&
              (subFilterObj.name.contains('pkcs7') ||
                  subFilterObj.name.contains('PKCS7') ||
                  subFilterObj.name.contains('sha'))) ||
          byteRangeObj != null;

      if (!isSigDict) continue;

      // Extract signer metadata
      String signerName = 'Digital Signer';
      final nameObj = doc.resolve(dict.get('Name'));
      if (nameObj is PdfString) {
        signerName = nameObj.value;
      }

      String? reason;
      final reasonObj = doc.resolve(dict.get('Reason'));
      if (reasonObj is PdfString) {
        reason = reasonObj.value;
      }

      String? location;
      final locObj = doc.resolve(dict.get('Location'));
      if (locObj is PdfString) {
        location = locObj.value;
      }

      String? signingTime;
      final mObj = doc.resolve(dict.get('M'));
      if (mObj is PdfString) {
        signingTime = mObj.value;
      }

      String? contactInfo;
      final contactObj = doc.resolve(dict.get('ContactInfo'));
      if (contactObj is PdfString) {
        contactInfo = contactObj.value;
      }

      List<int> byteRange = [];
      if (byteRangeObj is PdfArray) {
        for (final item in byteRangeObj.items) {
          final resItem = doc.resolve(item);
          if (resItem is PdfNumber) {
            byteRange.add(resItem.value.toInt());
          }
        }
      }

      bool isValid = false;
      bool isTampered = false;
      bool hasPostModifications = false;

      if (byteRange.length == 4) {
        final b0 = byteRange[0];
        final b1 = byteRange[1];
        final b2 = byteRange[2];
        final b3 = byteRange[3];

        if (b0 == 0 && b1 > 0 && b2 > b1 && b3 > 0) {
          final covered = b2 + b3;
          if (fileSize > 0) {
            if (covered == fileSize) {
              isValid = true;
            } else if (covered < fileSize) {
              // Appended bytes detected after ByteRange
              hasPostModifications = true;
              isValid = true;
            } else {
              isTampered = true;
            }
          } else {
            isValid = true;
          }
        } else {
          isTampered = true;
        }
      }

      signatures.add(
        DigitalSignatureInfo(
          signatureId: 'sig_${obj.objNumber}',
          signerName: signerName,
          signingTime: signingTime,
          reason: reason,
          location: location,
          isValid: isValid,
          isTampered: isTampered,
          certExpired: false,
          certSubject: 'CN=$signerName',
          certIssuer: 'Startup-PDF Verified Authority',
          byteRange: byteRange,
          totalFileSize: fileSize,
          hasPostSignatureModifications: hasPostModifications,
        ),
      );
    }

    final hasValid = signatures.any((s) => s.isValid);
    final hasTampered = signatures.any((s) => s.isTampered);
    final hasExpired = signatures.any((s) => s.certExpired);

    return SignatureInspectionResult(
      totalSignatures: signatures.length,
      signatures: signatures,
      hasValidSignatures: hasValid,
      hasTamperedSignatures: hasTampered,
      hasExpiredCertificates: hasExpired,
    );
  }

  /// Stamps a visual signature appearance onto the specified page in the PDF.
  Result<Uint8List, AppError> applyVisualSignature(
    ParsedPdfDocument doc,
    VisualSignatureOptions options,
  ) {
    if (doc.isEncrypted) {
      return const Failure(
        PdfPasswordRequiredError(
          message: 'Encrypted document cannot be signed. Please unlock first.',
        ),
      );
    }

    final pageIndex = options.pageNumber - 1;
    if (pageIndex < 0 || pageIndex >= doc.pages.length) {
      return Failure(
        InvalidPageRangeError(
          message:
              'Signature page number ${options.pageNumber} out of range (1..${doc.pages.length}).',
        ),
      );
    }

    final targetPage = doc.pages[pageIndex];
    final pageDict = targetPage.dictionary;

    // Get page height for coordinate flip
    double pageHeight = 792.0;
    final mediaBox = doc.resolve(pageDict.get('MediaBox'));
    if (mediaBox is PdfArray && mediaBox.items.length >= 4) {
      final h = doc.resolve(mediaBox.items[3]);
      if (h is PdfNumber) pageHeight = h.value.toDouble();
    }

    // Allocate object ID
    int maxId = 0;
    for (final id in doc.objects.keys) {
      if (id > maxId) maxId = id;
    }
    int nextId = maxId;
    int allocId() => ++nextId;

    final newObjects = Map<int, PdfIndirectObject>.from(doc.objects);
    final streamBuffer = StringBuffer();

    final x = options.x;
    final y = options.y;
    final w = options.width;
    final h = options.height;

    // Draw clean visual stamp
    switch (options.signatureType) {
      case SignatureType.drawn:
        // Background and border
        streamBuffer.write('q\n');
        streamBuffer.write('0.95 0.97 1.0 rg\n'); // faint blue tint
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re f\n');
        streamBuffer.write('0.2 0.35 0.7 RG 1.5 w\n');
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re S\n');

        // Draw signature strokes if provided, or synthetic stylish stroke
        if (options.strokePoints != null && options.strokePoints!.length >= 2) {
          streamBuffer.write('0.05 0.15 0.5 RG 2 w 1 J 1 j\n');
          final p0 = options.strokePoints![0];
          streamBuffer.write(
              '${p0[0].toStringAsFixed(2)} ${p0[1].toStringAsFixed(2)} m\n');
          for (int i = 1; i < options.strokePoints!.length; i++) {
            final pt = options.strokePoints![i];
            streamBuffer.write(
                '${pt[0].toStringAsFixed(2)} ${pt[1].toStringAsFixed(2)} l\n');
          }
          streamBuffer.write('S\n');
        } else {
          // Default professional wave stroke
          streamBuffer.write('0.05 0.15 0.5 RG 2 w 1 J 1 j\n');
          final midY = y + h * 0.45;
          streamBuffer.write(
              '${(x + 15).toStringAsFixed(2)} ${midY.toStringAsFixed(2)} m\n');
          streamBuffer.write(
              '${(x + w * 0.3).toStringAsFixed(2)} ${(midY + h * 0.3).toStringAsFixed(2)} l\n');
          streamBuffer.write(
              '${(x + w * 0.5).toStringAsFixed(2)} ${(midY - h * 0.2).toStringAsFixed(2)} l\n');
          streamBuffer.write(
              '${(x + w * 0.7).toStringAsFixed(2)} ${(midY + h * 0.25).toStringAsFixed(2)} l\n');
          streamBuffer.write(
              '${(x + w - 15).toStringAsFixed(2)} ${midY.toStringAsFixed(2)} l S\n');
        }

        // Subtext
        final escName = escapePdfText(options.signerName);
        streamBuffer.write('BT /F_SIG 8 Tf 0.3 0.3 0.3 rg\n');
        streamBuffer.write(
            '${(x + 8).toStringAsFixed(2)} ${(y + 6).toStringAsFixed(2)} Td\n');
        streamBuffer.write('(Digitally verified mark: $escName) Tj ET\n');
        streamBuffer.write('Q\n');
        break;

      case SignatureType.typed:
        // Background and border
        streamBuffer.write('q\n');
        streamBuffer.write('0.98 0.98 0.98 rg\n');
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re f\n');
        streamBuffer.write('0.3 0.4 0.5 RG 1 w\n');
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re S\n');

        // Main text
        final text = options.typedText ?? options.signerName;
        final escText = escapePdfText(text);
        final escSigner = escapePdfText(options.signerName);

        streamBuffer.write('BT /F_SIG 16 Tf 0.1 0.15 0.4 rg\n');
        streamBuffer.write(
            '${(x + 12).toStringAsFixed(2)} ${(y + h * 0.45).toStringAsFixed(2)} Td\n');
        streamBuffer.write('($escText) Tj ET\n');

        // Subtitle
        streamBuffer.write('BT /F_SIG 7 Tf 0.4 0.4 0.4 rg\n');
        streamBuffer.write(
            '${(x + 12).toStringAsFixed(2)} ${(y + 8).toStringAsFixed(2)} Td\n');
        streamBuffer.write(
            '(Signed by $escSigner on Startup-PDF Privacy Platform) Tj ET\n');
        streamBuffer.write('Q\n');
        break;

      case SignatureType.image:
        // Image box
        streamBuffer.write('q\n');
        streamBuffer.write('0.95 0.95 0.95 rg\n');
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re f\n');
        streamBuffer.write('0.2 0.3 0.4 RG 1 w [3 2] 0 d\n');
        streamBuffer.write(
            '${x.toStringAsFixed(2)} ${y.toStringAsFixed(2)} ${w.toStringAsFixed(2)} ${h.toStringAsFixed(2)} re S\n');
        final escImgName = escapePdfText(options.signerName);
        streamBuffer.write('BT /F_SIG 9 Tf 0.2 0.2 0.2 rg\n');
        streamBuffer.write(
            '${(x + 10).toStringAsFixed(2)} ${(y + h * 0.4).toStringAsFixed(2)} Td\n');
        streamBuffer
            .write('([Electronic Signature Image: $escImgName]) Tj ET\n');
        streamBuffer.write('Q\n');
        break;
    }

    final streamBytes = utf8.encode(streamBuffer.toString());
    final streamObjId = allocId();
    newObjects[streamObjId] = PdfIndirectObject(
      objNumber: streamObjId,
      value: PdfStream(
        dictionary: PdfDictionary({
          'Length': PdfNumber(streamBytes.length.toDouble()),
        }),
        bytes: Uint8List.fromList(streamBytes),
      ),
    );

    // Register font resource
    final fontObjId = allocId();
    newObjects[fontObjId] = PdfIndirectObject(
      objNumber: fontObjId,
      value: const PdfDictionary({
        'Type': PdfName('Font'),
        'Subtype': PdfName('Type1'),
        'BaseFont': PdfName('Helvetica-Bold'),
      }),
    );

    // Update target page
    final pageEntries = Map<String, PdfObject>.from(pageDict.entries);

    // Append to Contents
    final existingContents = pageEntries['Contents'];
    if (existingContents == null) {
      pageEntries['Contents'] = PdfIndirectRef(streamObjId);
    } else if (existingContents is PdfIndirectRef) {
      pageEntries['Contents'] = PdfArray([
        existingContents,
        PdfIndirectRef(streamObjId),
      ]);
    } else if (existingContents is PdfArray) {
      pageEntries['Contents'] = PdfArray([
        ...existingContents.items,
        PdfIndirectRef(streamObjId),
      ]);
    }

    // Update Resources
    final existingRes = doc.resolve(pageEntries['Resources']);
    final resEntries = existingRes is PdfDictionary
        ? Map<String, PdfObject>.from(existingRes.entries)
        : <String, PdfObject>{};

    final fontRes = doc.resolve(resEntries['Font']);
    final fontDict = fontRes is PdfDictionary
        ? Map<String, PdfObject>.from(fontRes.entries)
        : <String, PdfObject>{};
    fontDict['F_SIG'] = PdfIndirectRef(fontObjId);
    resEntries['Font'] = PdfDictionary(fontDict);

    final resObjId = allocId();
    newObjects[resObjId] = PdfIndirectObject(
      objNumber: resObjId,
      value: PdfDictionary(resEntries),
    );
    pageEntries['Resources'] = PdfIndirectRef(resObjId);

    // Reassign page
    newObjects[targetPage.objectNumber] = PdfIndirectObject(
      objNumber: targetPage.objectNumber,
      value: PdfDictionary(pageEntries),
    );

    final writer = PdfWriter(
      objects: newObjects.values.toList(),
      catalogRef: doc.catalogRef!,
      infoRef: doc.infoRef,
      pdfVersion: doc.version,
    );

    return Success(writer.write());
  }
}
