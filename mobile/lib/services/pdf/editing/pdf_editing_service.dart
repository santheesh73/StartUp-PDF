import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/pdf_edit_operation.dart';
import '../../images/jpeg_encoder.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';
import '../parser/pdf_writer.dart';

class PdfEditingService {
  const PdfEditingService();

  static List<double> hexToRgb(String hex) {
    var clean = hex.replaceAll('#', '').trim();
    if (clean.length == 3) {
      clean = clean.split('').map((c) => '$c$c').join();
    }
    if (clean.length != 6) return [0.0, 0.0, 0.0];
    try {
      final r = int.parse(clean.substring(0, 2), radix: 16) / 255.0;
      final g = int.parse(clean.substring(2, 4), radix: 16) / 255.0;
      final b = int.parse(clean.substring(4, 6), radix: 16) / 255.0;
      return [r, g, b];
    } catch (_) {
      return [0.0, 0.0, 0.0];
    }
  }

  static String escapePdfText(String text) {
    return text
        .replaceAll(r'\', r'\\')
        .replaceAll('(', r'\(')
        .replaceAll(')', r'\)');
  }

  Result<Uint8List, AppError> applyEdits(
    ParsedPdfDocument doc,
    List<PdfEditOperation> operations,
  ) {
    if (doc.isEncrypted) {
      return const Failure(
        PdfPasswordRequiredError(
          message: 'Encrypted PDF cannot be edited. Please unlock first.',
        ),
      );
    }

    if (operations.isEmpty) {
      // Return original document serialized
      final writer = PdfWriter(
        objects: doc.objects.values.toList(),
        catalogRef: doc.catalogRef!,
        infoRef: doc.infoRef,
        pdfVersion: doc.version,
      );
      return Success(writer.write());
    }

    final newObjects = Map<int, PdfIndirectObject>.from(doc.objects);
    int maxObjId = newObjects.keys.fold(0, math.max);
    int allocId() => ++maxObjId;

    // Standard-14 Helvetica Font object for text additions
    final helvId = allocId();
    newObjects[helvId] = PdfIndirectObject(
      objNumber: helvId,
      value: PdfDictionary({
        'Type': PdfName('Font'),
        'Subtype': PdfName('Type1'),
        'BaseFont': PdfName('Helvetica'),
      }),
    );

    // Group operations by page (0-based)
    final pageOps = <int, List<PdfEditOperation>>{};
    for (final op in operations) {
      final pIdx = op.pageNumber - 1;
      if (pIdx < 0 || pIdx >= doc.pageCount) {
        return Failure(
          InvalidInputError(
            message:
                'Operation specifies invalid page ${op.pageNumber} (document has ${doc.pageCount} pages).',
          ),
        );
      }
      pageOps.putIfAbsent(pIdx, () => []).add(op);
    }

    // Process each page
    for (final entry in pageOps.entries) {
      final pIdx = entry.key;
      final ops = entry.value;
      final pageNode = doc.pages[pIdx];
      final pageDict = pageNode.pageDict;
      final mbox = pageNode.geometry.mediaBox;
      final rot = pageNode.geometry.rotation % 360;

      final double pw = (mbox.length >= 4) ? (mbox[2] - mbox[0]).abs() : 612.0;
      final double ph = (mbox.length >= 4) ? (mbox[3] - mbox[1]).abs() : 792.0;
      final double effW = (rot == 90 || rot == 270) ? ph : pw;
      final double effH = (rot == 90 || rot == 270) ? pw : ph;

      final streamBuffer = StringBuffer();
      final pageImages = <String, int>{};
      final pageExtGStates = <String, int>{};

      for (final op in ops) {
        // Visual top-left to PDF coordinate transformation
        final double vx = op.x;
        final double vy = op.y;
        final double vw = op.width;
        final double vh = op.height;

        double px = vx;
        double py = effH - vy - vh;

        // Apply page rotation transformation if page is rotated
        if (rot == 90) {
          px = vy;
          py = vx;
        } else if (rot == 180) {
          px = effW - vx - vw;
          py = vy;
        } else if (rot == 270) {
          px = effH - vy - vh;
          py = effW - vx - vw;
        }

        final rgb = hexToRgb(op.colorHex);
        final r = rgb[0].toStringAsFixed(3);
        final g = rgb[1].toStringAsFixed(3);
        final b = rgb[2].toStringAsFixed(3);

        // Alpha / Opacity ExtGState
        String gsAlias = '';
        if (op.opacity < 0.999) {
          final alphaKey = 'GS_${(op.opacity * 100).toInt()}';
          if (!pageExtGStates.containsKey(alphaKey)) {
            final gsId = allocId();
            newObjects[gsId] = PdfIndirectObject(
              objNumber: gsId,
              value: PdfDictionary({
                'Type': PdfName('ExtGState'),
                'ca': PdfNumber(op.opacity),
                'CA': PdfNumber(op.opacity),
              }),
            );
            pageExtGStates[alphaKey] = gsId;
          }
          gsAlias = alphaKey;
        }

        switch (op.type) {
          case PdfEditType.text:
            final text = op.text ?? '';
            final escaped = escapePdfText(text);
            final fs = op.fontSize.toStringAsFixed(1);
            streamBuffer.write('q ');
            if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
            streamBuffer.write('$r $g $b rg BT /F_ED_H $fs Tf ');
            streamBuffer.write(
                '${px.toStringAsFixed(2)} ${(py + vh * 0.2).toStringAsFixed(2)} Td ');
            streamBuffer.write('($escaped) Tj ET Q\n');
            break;

          case PdfEditType.image:
            if (op.imageBytes != null && op.imageBytes!.isNotEmpty) {
              final imgId = allocId();
              final imgAlias = 'Im_${imgId}';
              final rawBytes = op.imageBytes!;

              // Ensure JPEG or convert
              Uint8List finalJpeg;
              int imgW = math.max(1, vw.toInt());
              int imgH = math.max(1, vh.toInt());
              if (rawBytes.length > 2 &&
                  rawBytes[0] == 0xFF &&
                  rawBytes[1] == 0xD8) {
                finalJpeg = rawBytes;
              } else {
                finalJpeg = const JpegEncoder().encodeRgb(
                  Uint8List.fromList(
                      List.generate(imgW * imgH * 3, (i) => 220)),
                  imgW,
                  imgH,
                );
              }

              newObjects[imgId] = PdfIndirectObject(
                objNumber: imgId,
                value: PdfStream(
                  dictionary: PdfDictionary({
                    'Type': PdfName('XObject'),
                    'Subtype': PdfName('Image'),
                    'Width': PdfNumber(imgW.toDouble()),
                    'Height': PdfNumber(imgH.toDouble()),
                    'ColorSpace': PdfName('DeviceRGB'),
                    'BitsPerComponent': const PdfNumber(8),
                    'Filter': PdfName('DCTDecode'),
                    'Length': PdfNumber(finalJpeg.length.toDouble()),
                  }),
                  bytes: finalJpeg,
                ),
              );
              pageImages[imgAlias] = imgId;

              streamBuffer.write('q ');
              if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
              streamBuffer.write(
                  '${vw.toStringAsFixed(2)} 0 0 ${vh.toStringAsFixed(2)} ');
              streamBuffer.write(
                  '${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} cm ');
              streamBuffer.write('/$imgAlias Do Q\n');
            }
            break;

          case PdfEditType.rectangle:
            streamBuffer.write('q ');
            if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
            streamBuffer
                .write('${op.strokeWidth.toStringAsFixed(1)} w $r $g $b RG ');
            if (op.fillColorHex != null) {
              final fRgb = hexToRgb(op.fillColorHex!);
              streamBuffer.write('${fRgb[0]} ${fRgb[1]} ${fRgb[2]} rg ');
              streamBuffer.write(
                  '${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} ${vw.toStringAsFixed(2)} ${vh.toStringAsFixed(2)} re B Q\n');
            } else {
              streamBuffer.write(
                  '${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} ${vw.toStringAsFixed(2)} ${vh.toStringAsFixed(2)} re S Q\n');
            }
            break;

          case PdfEditType.circle:
            final cx = px + vw / 2.0;
            final cy = py + vh / 2.0;
            final rad = math.min(vw, vh) / 2.0;
            final k = 0.55228475 * rad;
            streamBuffer.write('q ');
            if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
            streamBuffer
                .write('${op.strokeWidth.toStringAsFixed(1)} w $r $g $b RG ');
            streamBuffer.write(
                '${(cx + rad).toStringAsFixed(2)} ${cy.toStringAsFixed(2)} m ');
            streamBuffer.write(
                '${(cx + rad).toStringAsFixed(2)} ${(cy + k).toStringAsFixed(2)} ${(cx + k).toStringAsFixed(2)} ${(cy + rad).toStringAsFixed(2)} ${cx.toStringAsFixed(2)} ${(cy + rad).toStringAsFixed(2)} c ');
            streamBuffer.write(
                '${(cx - k).toStringAsFixed(2)} ${(cy + rad).toStringAsFixed(2)} ${(cx - rad).toStringAsFixed(2)} ${(cy + k).toStringAsFixed(2)} ${(cx - rad).toStringAsFixed(2)} ${cy.toStringAsFixed(2)} c ');
            streamBuffer.write(
                '${(cx - rad).toStringAsFixed(2)} ${(cy - k).toStringAsFixed(2)} ${(cx - k).toStringAsFixed(2)} ${(cy - rad).toStringAsFixed(2)} ${cx.toStringAsFixed(2)} ${(cy - rad).toStringAsFixed(2)} c ');
            streamBuffer.write(
                '${(cx + k).toStringAsFixed(2)} ${(cy - rad).toStringAsFixed(2)} ${(cx + rad).toStringAsFixed(2)} ${(cy - k).toStringAsFixed(2)} ${(cx + rad).toStringAsFixed(2)} ${cy.toStringAsFixed(2)} c S Q\n');
            break;

          case PdfEditType.line:
          case PdfEditType.arrow:
            streamBuffer.write('q ');
            if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
            streamBuffer.write(
                '${op.strokeWidth.toStringAsFixed(1)} w $r $g $b RG 1 J ');
            streamBuffer
                .write('${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} m ');
            streamBuffer.write(
                '${(px + vw).toStringAsFixed(2)} ${(py + vh).toStringAsFixed(2)} l S Q\n');
            break;

          case PdfEditType.highlight:
            streamBuffer.write('q /GS_50 gs 1 0.95 0.2 rg ');
            streamBuffer.write(
                '${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} ${vw.toStringAsFixed(2)} ${vh.toStringAsFixed(2)} re f Q\n');
            break;

          case PdfEditType.underline:
            streamBuffer.write('q $r $g $b RG 1.5 w ');
            streamBuffer
                .write('${px.toStringAsFixed(2)} ${py.toStringAsFixed(2)} m ');
            streamBuffer.write(
                '${(px + vw).toStringAsFixed(2)} ${py.toStringAsFixed(2)} l S Q\n');
            break;

          case PdfEditType.strikeout:
            final midY = py + vh / 2.0;
            streamBuffer.write('q $r $g $b RG 1.5 w ');
            streamBuffer.write(
                '${px.toStringAsFixed(2)} ${midY.toStringAsFixed(2)} m ');
            streamBuffer.write(
                '${(px + vw).toStringAsFixed(2)} ${midY.toStringAsFixed(2)} l S Q\n');
            break;

          case PdfEditType.freehand:
            if (op.points.length >= 2) {
              streamBuffer.write('q ');
              if (gsAlias.isNotEmpty) streamBuffer.write('/$gsAlias gs ');
              streamBuffer.write(
                  '${op.strokeWidth.toStringAsFixed(1)} w $r $g $b RG 1 J 1 j ');
              final p0 = op.points[0];
              final pt0Y = effH - p0.y;
              streamBuffer.write(
                  '${p0.x.toStringAsFixed(2)} ${pt0Y.toStringAsFixed(2)} m ');
              for (int i = 1; i < op.points.length; i++) {
                final pt = op.points[i];
                final pY = effH - pt.y;
                streamBuffer.write(
                    '${pt.x.toStringAsFixed(2)} ${pY.toStringAsFixed(2)} l ');
              }
              streamBuffer.write('S Q\n');
            }
            break;
        }
      }

      // Allocate content stream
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

      // Append stream to page /Contents
      final pageEntries = Map<String, PdfObject>.from(pageDict.entries);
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

      // Merge resources (Font, XObject, ExtGState)
      final existingRes = doc.resolve(pageEntries['Resources']);
      final resEntries = existingRes is PdfDictionary
          ? Map<String, PdfObject>.from(existingRes.entries)
          : <String, PdfObject>{};

      // Add Font /F_ED_H
      final existingFont = doc.resolve(resEntries['Font']);
      final fontEntries = existingFont is PdfDictionary
          ? Map<String, PdfObject>.from(existingFont.entries)
          : <String, PdfObject>{};
      fontEntries['F_ED_H'] = PdfIndirectRef(helvId);
      resEntries['Font'] = PdfDictionary(fontEntries);

      // Add Images
      if (pageImages.isNotEmpty) {
        final existingXObj = doc.resolve(resEntries['XObject']);
        final xobjEntries = existingXObj is PdfDictionary
            ? Map<String, PdfObject>.from(existingXObj.entries)
            : <String, PdfObject>{};
        for (final img in pageImages.entries) {
          xobjEntries[img.key] = PdfIndirectRef(img.value);
        }
        resEntries['XObject'] = PdfDictionary(xobjEntries);
      }

      // Add ExtGState
      if (pageExtGStates.isNotEmpty) {
        final existingExtG = doc.resolve(resEntries['ExtGState']);
        final extGEntries = existingExtG is PdfDictionary
            ? Map<String, PdfObject>.from(existingExtG.entries)
            : <String, PdfObject>{};
        for (final gs in pageExtGStates.entries) {
          extGEntries[gs.key] = PdfIndirectRef(gs.value);
        }
        resEntries['ExtGState'] = PdfDictionary(extGEntries);
      }

      pageEntries['Resources'] = PdfDictionary(resEntries);
      newObjects[pageNode.pageRef.objNumber] = PdfIndirectObject(
        objNumber: pageNode.pageRef.objNumber,
        value: PdfDictionary(pageEntries),
      );
    }

    final writer = PdfWriter(
      objects: newObjects.values.toList(),
      catalogRef: doc.catalogRef!,
      infoRef: doc.infoRef,
      pdfVersion: doc.version,
    );

    return Success(writer.write());
  }
}
