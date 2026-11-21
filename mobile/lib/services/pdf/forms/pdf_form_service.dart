import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/pdf_form_field.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';
import '../parser/pdf_writer.dart';

class PdfFormService {
  const PdfFormService();

  static String escapePdfText(String text) {
    return text
        .replaceAll(r'\', r'\\')
        .replaceAll('(', r'\(')
        .replaceAll(')', r'\)');
  }

  List<PdfFormFieldModel> inspectForms(ParsedPdfDocument doc) {
    if (doc.isEncrypted || doc.catalogRef == null) return [];

    final catalogObj = doc.objects[doc.catalogRef!.objNumber];
    if (catalogObj == null || catalogObj.value is! PdfDictionary) return [];

    final catalogDict = catalogObj.value as PdfDictionary;
    final acroFormObj = doc.resolve(catalogDict.entries['AcroForm']);
    if (acroFormObj is! PdfDictionary) return [];

    final fieldsArray = doc.resolve(acroFormObj.entries['Fields']);
    if (fieldsArray is! PdfArray) return [];

    final result = <PdfFormFieldModel>[];

    // Build map of widget objNumber -> (pageIndex, rect)
    final widgetPageMap = <int, (int, List<double>?)>{};
    for (int pIdx = 0; pIdx < doc.pages.length; pIdx++) {
      final pNode = doc.pages[pIdx];
      final annotsObj = doc.resolve(pNode.pageDict.entries['Annots']);
      if (annotsObj is PdfArray) {
        for (final item in annotsObj.items) {
          if (item is PdfIndirectRef) {
            final wObj = doc.objects[item.objNumber];
            if (wObj != null && wObj.value is PdfDictionary) {
              final wDict = wObj.value as PdfDictionary;
              List<double>? rect;
              final rectObj = doc.resolve(wDict.entries['Rect']);
              if (rectObj is PdfArray && rectObj.items.length >= 4) {
                rect = rectObj.items
                    .take(4)
                    .map((n) => n is PdfNumber ? n.value.toDouble() : 0.0)
                    .toList();
              }
              widgetPageMap[item.objNumber] = (pIdx + 1, rect);
            }
          }
        }
      }
    }

    for (final fieldRef in fieldsArray.items) {
      if (fieldRef is! PdfIndirectRef) continue;
      _collectField(fieldRef.objNumber, doc, widgetPageMap, result);
    }

    return result;
  }

  void _collectField(
    int objId,
    ParsedPdfDocument doc,
    Map<int, (int, List<double>?)> widgetPageMap,
    List<PdfFormFieldModel> result,
  ) {
    final obj = doc.objects[objId];
    if (obj == null || obj.value is! PdfDictionary) return;
    final dict = obj.value as PdfDictionary;

    final nameObj = doc.resolve(dict.entries['T']);
    final fieldName = nameObj is PdfString
        ? nameObj.value
        : (nameObj is PdfName ? nameObj.name : 'field_$objId');

    final ftObj = doc.resolve(dict.entries['FT']);
    final ftName = ftObj is PdfName ? ftObj.name : '';

    final ffObj = doc.resolve(dict.entries['Ff']);
    final ff = ffObj is PdfNumber ? ffObj.value.toInt() : 0;

    PdfFormFieldType type = PdfFormFieldType.text;
    if (ftName == 'Btn') {
      if ((ff & (1 << 15)) != 0) {
        type = PdfFormFieldType.radio;
      } else if ((ff & (1 << 16)) == 0) {
        type = PdfFormFieldType.checkbox;
      }
    } else if (ftName == 'Ch') {
      type = PdfFormFieldType.dropdown;
    } else if (ftName == 'Sig') {
      type = PdfFormFieldType.signature;
    }

    // Value
    dynamic val;
    final vObj = doc.resolve(dict.entries['V']);
    if (vObj is PdfString) {
      val = vObj.value;
    } else if (vObj is PdfName) {
      val = (type == PdfFormFieldType.checkbox)
          ? (vObj.name != 'Off')
          : vObj.name;
    }

    // Options
    final options = <String>[];
    final optObj = doc.resolve(dict.entries['Opt']);
    if (optObj is PdfArray) {
      for (final optItem in optObj.items) {
        final resOpt = doc.resolve(optItem);
        if (resOpt is PdfString) {
          options.add(resOpt.value);
        } else if (resOpt is PdfArray && resOpt.items.isNotEmpty) {
          final first = doc.resolve(resOpt.items.first);
          if (first is PdfString) options.add(first.value);
        }
      }
    }

    final pageInfo = widgetPageMap[objId];
    result.add(
      PdfFormFieldModel(
        name: fieldName,
        type: type,
        value: val,
        readOnly: (ff & 1) != 0,
        required: (ff & 2) != 0,
        multiline: (ff & (1 << 12)) != 0,
        options: options,
        page: pageInfo?.$1,
        rect: pageInfo?.$2,
        objectId: objId,
      ),
    );
  }

  Result<Uint8List, AppError> fillForms(
    ParsedPdfDocument doc,
    Map<String, dynamic> fieldValues, {
    bool flatten = false,
  }) {
    if (doc.isEncrypted) {
      return const Failure(
        PdfPasswordRequiredError(
          message: 'Encrypted PDF forms cannot be filled. Please unlock first.',
        ),
      );
    }

    final detectedFields = inspectForms(doc);
    final fieldMap = {for (final f in detectedFields) f.name: f};

    // Check for read-only violations
    for (final entry in fieldValues.entries) {
      final f = fieldMap[entry.key];
      if (f != null && f.readOnly) {
        return Failure(
          InvalidInputError(
            message: 'Cannot update read-only form field: ${entry.key}',
          ),
        );
      }
    }

    final newObjects = Map<int, PdfIndirectObject>.from(doc.objects);
    int maxObjId = newObjects.keys.fold(0, math.max);
    int allocId() => ++maxObjId;

    if (flatten) {
      // 1. Convert field appearances directly into static page content streams
      final pageFlattenCmds = <int, List<String>>{};
      for (final f in detectedFields) {
        final val =
            fieldValues.containsKey(f.name) ? fieldValues[f.name] : f.value;
        if (val == null || f.page == null || f.rect == null) continue;
        final pIdx = f.page! - 1;
        if (pIdx < 0 || pIdx >= doc.pages.length) continue;

        final r = f.rect!;
        final llx = math.min(r[0], r[2]);
        final lly = math.min(r[1], r[3]);
        final wBox = (r[2] - r[0]).abs();
        final hBox = (r[3] - r[1]).abs();

        if (f.type == PdfFormFieldType.checkbox) {
          final isChecked = val == true || val == 'Yes' || val == 'true';
          final buf = StringBuffer();
          buf.write(
              'q 0.98 0.98 0.98 rg 0.3 0.3 0.3 RG 1 w ${llx.toStringAsFixed(2)} ${lly.toStringAsFixed(2)} ${wBox.toStringAsFixed(2)} ${hBox.toStringAsFixed(2)} re B ');
          if (isChecked) {
            buf.write('0.1 0.1 0.1 RG 1.8 w ');
            buf.write(
                '${(llx + wBox * 0.2).toStringAsFixed(2)} ${(lly + hBox * 0.48).toStringAsFixed(2)} m ');
            buf.write(
                '${(llx + wBox * 0.42).toStringAsFixed(2)} ${(lly + hBox * 0.22).toStringAsFixed(2)} l ');
            buf.write(
                '${(llx + wBox * 0.82).toStringAsFixed(2)} ${(lly + hBox * 0.78).toStringAsFixed(2)} l S ');
          }
          buf.write('Q\n');
          pageFlattenCmds.putIfAbsent(pIdx, () => []).add(buf.toString());
        } else {
          final textVal = val.toString();
          final escaped = escapePdfText(textVal);
          final fs = math.max(8.0, math.min(14.0, hBox * 0.6));
          final ty = lly + math.max(2.0, (hBox - fs) / 2.0 + 1.5);
          final buf = StringBuffer();
          buf.write(
              'q 0.98 0.99 1 rg 0.5 0.5 0.5 RG 0.8 w ${llx.toStringAsFixed(2)} ${lly.toStringAsFixed(2)} ${wBox.toStringAsFixed(2)} ${hBox.toStringAsFixed(2)} re B ');
          buf.write(
              'BT /F_FL_H ${fs.toStringAsFixed(1)} Tf 0.05 0.05 0.05 rg ${(llx + 4).toStringAsFixed(2)} ${ty.toStringAsFixed(2)} Td ($escaped) Tj ET Q\n');
          pageFlattenCmds.putIfAbsent(pIdx, () => []).add(buf.toString());
        }
      }

      // Font for flattened text
      final flatFontId = allocId();
      newObjects[flatFontId] = PdfIndirectObject(
        objNumber: flatFontId,
        value: PdfDictionary({
          'Type': PdfName('Font'),
          'Subtype': PdfName('Type1'),
          'BaseFont': PdfName('Helvetica'),
        }),
      );

      // Write flattened streams and remove widget annotations from each page
      for (int pIdx = 0; pIdx < doc.pages.length; pIdx++) {
        final pNode = doc.pages[pIdx];
        final pEntries = Map<String, PdfObject>.from(pNode.pageDict.entries);

        // Strip Annots
        pEntries.remove('Annots');

        final cmds = pageFlattenCmds[pIdx];
        if (cmds != null && cmds.isNotEmpty) {
          final flatBytes = utf8.encode(cmds.join('\n'));
          final flatStreamId = allocId();
          newObjects[flatStreamId] = PdfIndirectObject(
            objNumber: flatStreamId,
            value: PdfStream(
              dictionary: PdfDictionary({
                'Length': PdfNumber(flatBytes.length.toDouble()),
              }),
              bytes: Uint8List.fromList(flatBytes),
            ),
          );

          final existingContents = pEntries['Contents'];
          if (existingContents == null) {
            pEntries['Contents'] = PdfIndirectRef(flatStreamId);
          } else if (existingContents is PdfIndirectRef) {
            pEntries['Contents'] = PdfArray([
              existingContents,
              PdfIndirectRef(flatStreamId),
            ]);
          } else if (existingContents is PdfArray) {
            pEntries['Contents'] = PdfArray([
              ...existingContents.items,
              PdfIndirectRef(flatStreamId),
            ]);
          }

          // Merge font
          final existingRes = doc.resolve(pEntries['Resources']);
          final resEntries = existingRes is PdfDictionary
              ? Map<String, PdfObject>.from(existingRes.entries)
              : <String, PdfObject>{};
          final existingFont = doc.resolve(resEntries['Font']);
          final fontEntries = existingFont is PdfDictionary
              ? Map<String, PdfObject>.from(existingFont.entries)
              : <String, PdfObject>{};
          fontEntries['F_FL_H'] = PdfIndirectRef(flatFontId);
          resEntries['Font'] = PdfDictionary(fontEntries);
          pEntries['Resources'] = PdfDictionary(resEntries);
        }

        newObjects[pNode.pageRef.objNumber] = PdfIndirectObject(
          objNumber: pNode.pageRef.objNumber,
          value: PdfDictionary(pEntries),
        );
      }

      // Strip AcroForm from Catalog
      if (doc.catalogRef != null) {
        final catObj = doc.objects[doc.catalogRef!.objNumber];
        if (catObj != null && catObj.value is PdfDictionary) {
          final catEntries = Map<String, PdfObject>.from(
              (catObj.value as PdfDictionary).entries)
            ..remove('AcroForm');
          newObjects[doc.catalogRef!.objNumber] = PdfIndirectObject(
            objNumber: doc.catalogRef!.objNumber,
            value: PdfDictionary(catEntries),
          );
        }
      }
    } else {
      // 2. Interactive Update of /V and /AS
      for (final entry in fieldValues.entries) {
        final f = fieldMap[entry.key];
        if (f == null) continue;

        final targetObj = newObjects[f.objectId];
        if (targetObj == null || targetObj.value is! PdfDictionary) continue;

        final entries = Map<String, PdfObject>.from(
            (targetObj.value as PdfDictionary).entries);

        if (f.type == PdfFormFieldType.checkbox) {
          final isTrue = entry.value == true ||
              entry.value == 'Yes' ||
              entry.value == 'true';
          final state = isTrue ? PdfName(f.onState) : PdfName('Off');
          entries['V'] = state;
          entries['AS'] = state;
        } else {
          entries['V'] = PdfString(entry.value.toString());
        }

        newObjects[f.objectId] = PdfIndirectObject(
          objNumber: f.objectId,
          value: PdfDictionary(entries),
        );
      }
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
