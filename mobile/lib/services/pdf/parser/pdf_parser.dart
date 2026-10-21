import 'dart:convert';
import 'dart:typed_data';
import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/pdf_document.dart';
import 'pdf_lexer.dart';
import 'pdf_types.dart';

/// Represents a parsed single page within the document page tree.
class PdfPageNode {
  final int pageIndex; // 0-based
  final PdfIndirectRef pageRef;
  final PdfDictionary pageDict;
  final PdfPageGeometry geometry;

  const PdfPageNode({
    required this.pageIndex,
    required this.pageRef,
    required this.pageDict,
    required this.geometry,
  });
}

/// In-memory representation of an ISO 32000-1 parsed PDF document.
class ParsedPdfDocument {
  final String version;
  final bool isEncrypted;
  final Map<int, PdfIndirectObject> objects;
  final PdfDictionary trailer;
  final PdfIndirectRef? catalogRef;
  final PdfIndirectRef? infoRef;
  final List<PdfPageNode> pages;
  final PdfDocumentMetadata metadata;

  const ParsedPdfDocument({
    required this.version,
    required this.isEncrypted,
    required this.objects,
    required this.trailer,
    this.catalogRef,
    this.infoRef,
    required this.pages,
    required this.metadata,
  });

  int get pageCount => pages.length;

  PdfObject? resolve(PdfObject? obj) {
    if (obj is PdfIndirectRef) {
      return objects[obj.objNumber]?.value;
    }
    return obj;
  }
}

/// High-performance, memory-safe parser for ISO 32000-1 PDF documents.
class PdfParser {
  final Uint8List bytes;
  final Map<int, int> _objectOffsets = {};

  PdfParser(this.bytes);

  /// Parse the entire PDF byte stream into a [ParsedPdfDocument].
  Result<ParsedPdfDocument, AppError> parse() {
    if (bytes.length < 32) {
      return const Failure(
        PdfCorruptedError(
            message: 'File is too small to be a valid PDF document.'),
      );
    }

    // 1. Verify %PDF- magic header
    final headerSlice = utf8.decode(
        bytes.sublist(0, bytes.length > 1024 ? 1024 : bytes.length),
        allowMalformed: true);
    final headerMatch = RegExp(r'%PDF-(\d+\.\d+)').firstMatch(headerSlice);
    if (headerMatch == null) {
      return const Failure(
        PdfCorruptedError(
            message: 'Invalid PDF header: missing %PDF- magic bytes.'),
      );
    }
    final version = headerMatch.group(1) ?? '1.7';

    // 2. Discover indirect object offsets
    _scanObjectOffsets();

    if (_objectOffsets.isEmpty) {
      return const Failure(
        PdfCorruptedError(message: 'No PDF indirect objects found in file.'),
      );
    }

    // 3. Find and parse trailer dictionary
    final trailerResult = _findTrailer();
    final PdfDictionary trailer;
    if (trailerResult.isSuccess) {
      trailer = trailerResult.dataOrNull!;
    } else {
      trailer = const PdfDictionary();
    }

    // 4. Check for encryption (/Encrypt dictionary)
    final bool isEncrypted =
        trailer.containsKey('Encrypt') || _hasEncryptionObject();
    if (isEncrypted) {
      return const Failure(
        PdfPasswordRequiredError(
          message:
              'The document is password-protected and requires decryption.',
        ),
      );
    }

    // 5. Parse all indirect objects
    final Map<int, PdfIndirectObject> objects = {};
    for (final entry in _objectOffsets.entries) {
      final objId = entry.key;
      final offset = entry.value;
      final parsedObj = _parseIndirectObjectAt(offset, expectedId: objId);
      if (parsedObj != null) {
        objects[objId] = parsedObj;
      }
    }

    // 6. Locate Catalog (/Root)
    PdfIndirectRef? catalogRef;
    if (trailer['Root'] is PdfIndirectRef) {
      catalogRef = trailer['Root'] as PdfIndirectRef;
    } else {
      // Fallback: search objects for /Type /Catalog
      for (final obj in objects.values) {
        if (obj.value is PdfDictionary) {
          final dict = obj.value as PdfDictionary;
          final typeObj = dict['Type'];
          if (typeObj is PdfName && typeObj.cleanName == 'Catalog') {
            catalogRef = obj.toRef();
            break;
          }
        }
      }
    }

    if (catalogRef == null || !objects.containsKey(catalogRef.objNumber)) {
      return const Failure(
        PdfCorruptedError(
            message: 'Document catalog (/Root) not found or corrupted.'),
      );
    }

    final catalogDict = objects[catalogRef.objNumber]?.value;
    if (catalogDict is! PdfDictionary) {
      return const Failure(
        PdfCorruptedError(message: 'Catalog is not a valid PDF dictionary.'),
      );
    }

    // 7. Locate Page Tree (/Pages)
    final pagesRefObj = catalogDict['Pages'];
    if (pagesRefObj is! PdfIndirectRef) {
      return const Failure(
        PdfCorruptedError(
            message: 'Catalog missing valid /Pages indirect reference.'),
      );
    }

    // 8. Traverse Page Tree to extract all leaf pages
    final List<PdfPageNode> leafPages = [];
    _collectLeafPages(pagesRefObj, objects, leafPages);

    if (leafPages.isEmpty) {
      return const Failure(
        PdfCorruptedError(message: 'Document contains 0 readable pages.'),
      );
    }

    // 9. Extract metadata (/Info)
    PdfIndirectRef? infoRef;
    if (trailer['Info'] is PdfIndirectRef) {
      infoRef = trailer['Info'] as PdfIndirectRef;
    }
    final metadata = _extractMetadata(infoRef, objects, version);

    return Success(
      ParsedPdfDocument(
        version: version,
        isEncrypted: false,
        objects: objects,
        trailer: trailer,
        catalogRef: catalogRef,
        infoRef: infoRef,
        pages: leafPages,
        metadata: metadata,
      ),
    );
  }

  void _scanObjectOffsets() {
    final pattern = RegExp(r'(?:^|[\r\n])\s*(\d+)\s+(\d+)\s+obj');
    final latin1Str = latin1.decode(bytes);
    final matches = pattern.allMatches(latin1Str);

    for (final m in matches) {
      final objId = int.tryParse(m.group(1)!);
      if (objId != null) {
        // Offset starts after matched whitespace
        final matchStart = m.start;
        var offset = matchStart;
        while (offset < bytes.length &&
            (bytes[offset] == 10 ||
                bytes[offset] == 13 ||
                bytes[offset] == 32)) {
          offset++;
        }
        _objectOffsets[objId] = offset;
      }
    }
  }

  bool _hasEncryptionObject() {
    final latin1Str = latin1.decode(bytes);
    return RegExp(r'/Encrypt\s+(?:\d+\s+\d+\s+R|<<)').hasMatch(latin1Str);
  }

  Result<PdfDictionary, AppError> _findTrailer() {
    final latin1Str = latin1.decode(bytes);
    var searchIdx = bytes.length;
    while (true) {
      final trailerIdx = latin1Str.lastIndexOf('trailer', searchIdx);
      if (trailerIdx == -1) {
        return const Failure(PdfCorruptedError(message: 'Trailer not found'));
      }

      final lexer = PdfLexer(bytes)..seek(trailerIdx + 7);
      final token = lexer.nextToken();
      if (token.type == PdfTokenType.dictOpen) {
        final dict = _parseDictionary(lexer);
        return Success(dict);
      }
      searchIdx = trailerIdx - 1;
      if (searchIdx < 0) {
        return const Failure(
            PdfCorruptedError(message: 'Trailer is not followed by <<'));
      }
    }
  }

  PdfIndirectObject? _parseIndirectObjectAt(int offset, {int? expectedId}) {
    final lexer = PdfLexer(bytes)..seek(offset);

    final idToken = lexer.nextToken();
    if (idToken.type != PdfTokenType.number ||
        idToken.objectValue is! PdfNumber) {
      return null;
    }
    final objNumber = (idToken.objectValue as PdfNumber).toInt();

    final genToken = lexer.nextToken();
    if (genToken.type != PdfTokenType.number ||
        genToken.objectValue is! PdfNumber) {
      return null;
    }
    final genNumber = (genToken.objectValue as PdfNumber).toInt();

    final objToken = lexer.nextToken();
    if (objToken.text != 'obj') return null;

    final value = _parseValue(lexer);
    if (value == null) return null;

    // Check if followed by stream
    final nextTok = lexer.nextToken();
    if (nextTok.text == 'stream' && value is PdfDictionary) {
      // Find stream byte boundaries
      // skip single CR, LF, or CRLF after 'stream'
      var streamStart = lexer.position;
      if (streamStart < bytes.length && bytes[streamStart] == 13) streamStart++;
      if (streamStart < bytes.length && bytes[streamStart] == 10) streamStart++;

      // Find 'endstream'
      int endStreamOffset = -1;
      final latin1Str = latin1.decode(bytes);
      endStreamOffset = latin1Str.indexOf('endstream', streamStart);
      if (endStreamOffset != -1) {
        // Strip trailing CR/LF before endstream
        var streamEnd = endStreamOffset;
        if (streamEnd > streamStart && bytes[streamEnd - 1] == 10) streamEnd--;
        if (streamEnd > streamStart && bytes[streamEnd - 1] == 13) streamEnd--;

        final streamData = bytes.sublist(streamStart, streamEnd);
        return PdfIndirectObject(
          objNumber: objNumber,
          genNumber: genNumber,
          value: PdfStream(dictionary: value, bytes: streamData),
        );
      }
    }

    return PdfIndirectObject(
      objNumber: objNumber,
      genNumber: genNumber,
      value: value,
    );
  }

  PdfObject? _parseValue(PdfLexer lexer) {
    final tok = lexer.nextToken();
    if (tok.type == PdfTokenType.eof) return null;

    if (tok.type == PdfTokenType.dictOpen) {
      return _parseDictionary(lexer);
    }
    if (tok.type == PdfTokenType.arrayOpen) {
      return _parseArray(lexer);
    }
    if (tok.type == PdfTokenType.name) {
      return tok.objectValue;
    }
    if (tok.type == PdfTokenType.string) {
      return tok.objectValue;
    }
    if (tok.type == PdfTokenType.boolean) {
      return tok.objectValue;
    }
    if (tok.type == PdfTokenType.nullToken) {
      return tok.objectValue;
    }
    if (tok.type == PdfTokenType.number) {
      final num1 = (tok.objectValue as PdfNumber).toInt();
      // Check for indirect reference: <num1> <num2> R
      final savedPos = lexer.position;
      final tok2 = lexer.nextToken();
      if (tok2.type == PdfTokenType.number) {
        final tok3 = lexer.nextToken();
        if (tok3.text == 'R') {
          final num2 = (tok2.objectValue as PdfNumber).toInt();
          return PdfIndirectRef(num1, num2);
        }
      }
      // Rewind if not an indirect reference
      lexer.seek(savedPos);
      return tok.objectValue;
    }

    return null;
  }

  PdfDictionary _parseDictionary(PdfLexer lexer) {
    final entries = <String, PdfObject>{};
    while (!lexer.isEof) {
      final keyToken = lexer.nextToken();
      if (keyToken.type == PdfTokenType.dictClose ||
          keyToken.type == PdfTokenType.eof) {
        break;
      }
      if (keyToken.type == PdfTokenType.name) {
        final keyName = (keyToken.objectValue as PdfName).cleanName;
        final valueObj = _parseValue(lexer);
        if (valueObj != null) {
          entries[keyName] = valueObj;
        }
      }
    }
    return PdfDictionary(entries);
  }

  PdfArray _parseArray(PdfLexer lexer) {
    final items = <PdfObject>[];
    while (!lexer.isEof) {
      final token = lexer.nextToken();
      if (token.type == PdfTokenType.arrayClose ||
          token.type == PdfTokenType.eof) {
        break;
      }
      lexer.seek(token.offset);
      final item = _parseValue(lexer);
      if (item != null) {
        items.add(item);
      }
    }
    return PdfArray(items);
  }

  void _collectLeafPages(
    PdfIndirectRef nodeRef,
    Map<int, PdfIndirectObject> objects,
    List<PdfPageNode> leafPages,
  ) {
    final nodeObj = objects[nodeRef.objNumber]?.value;
    if (nodeObj is! PdfDictionary) return;

    final typeObj = nodeObj['Type'];
    final typeName = (typeObj is PdfName) ? typeObj.cleanName : '';

    if (typeName == 'Page') {
      final geometry = _extractPageGeometry(nodeObj, leafPages.length, objects);
      leafPages.add(
        PdfPageNode(
          pageIndex: leafPages.length,
          pageRef: nodeRef,
          pageDict: nodeObj,
          geometry: geometry,
        ),
      );
      return;
    }

    // If /Type /Pages, traverse /Kids
    final kidsObj = nodeObj['Kids'];
    if (kidsObj is PdfArray) {
      for (final child in kidsObj.items) {
        if (child is PdfIndirectRef) {
          _collectLeafPages(child, objects, leafPages);
        }
      }
    }
  }

  PdfPageGeometry _extractPageGeometry(
    PdfDictionary pageDict,
    int pageIndex,
    Map<int, PdfIndirectObject> objects,
  ) {
    double width = 612.0; // standard Letter width
    double height = 792.0; // standard Letter height

    // Check MediaBox on page, or inherit from Parent /Pages
    PdfArray? mediaBoxObj;
    if (pageDict['MediaBox'] is PdfArray) {
      mediaBoxObj = pageDict['MediaBox'] as PdfArray;
    } else if (pageDict['Parent'] is PdfIndirectRef) {
      final parentRef = pageDict['Parent'] as PdfIndirectRef;
      final parentVal = objects[parentRef.objNumber]?.value;
      if (parentVal is PdfDictionary && parentVal['MediaBox'] is PdfArray) {
        mediaBoxObj = parentVal['MediaBox'] as PdfArray;
      }
    }

    if (mediaBoxObj != null && mediaBoxObj.length >= 4) {
      final x1 = (mediaBoxObj[0] is PdfNumber)
          ? (mediaBoxObj[0] as PdfNumber).toDouble()
          : 0.0;
      final y1 = (mediaBoxObj[1] is PdfNumber)
          ? (mediaBoxObj[1] as PdfNumber).toDouble()
          : 0.0;
      final x2 = (mediaBoxObj[2] is PdfNumber)
          ? (mediaBoxObj[2] as PdfNumber).toDouble()
          : 612.0;
      final y2 = (mediaBoxObj[3] is PdfNumber)
          ? (mediaBoxObj[3] as PdfNumber).toDouble()
          : 792.0;
      width = (x2 - x1).abs();
      height = (y2 - y1).abs();
    }

    int rotation = 0;
    PdfNumber? rotateObj;
    if (pageDict['Rotate'] is PdfNumber) {
      rotateObj = pageDict['Rotate'] as PdfNumber;
    } else if (pageDict['Parent'] is PdfIndirectRef) {
      final parentRef = pageDict['Parent'] as PdfIndirectRef;
      final parentVal = objects[parentRef.objNumber]?.value;
      if (parentVal is PdfDictionary && parentVal['Rotate'] is PdfNumber) {
        rotateObj = parentVal['Rotate'] as PdfNumber;
      }
    }
    if (rotateObj != null) {
      rotation = (rotateObj.toInt() % 360 + 360) % 360;
    }

    return PdfPageGeometry(
      pageIndex: pageIndex,
      width: width,
      height: height,
      rotation: rotation,
    );
  }

  PdfDocumentMetadata _extractMetadata(
    PdfIndirectRef? infoRef,
    Map<int, PdfIndirectObject> objects,
    String version,
  ) {
    if (infoRef == null || !objects.containsKey(infoRef.objNumber)) {
      return PdfDocumentMetadata(pdfVersion: version);
    }

    final infoObj = objects[infoRef.objNumber]?.value;
    if (infoObj is! PdfDictionary) {
      return PdfDocumentMetadata(pdfVersion: version);
    }

    String? getString(String key) {
      final val = infoObj[key];
      if (val is PdfString) return val.value;
      return null;
    }

    return PdfDocumentMetadata(
      title: getString('Title'),
      author: getString('Author'),
      subject: getString('Subject'),
      keywords: getString('Keywords'),
      creator: getString('Creator'),
      producer: getString('Producer'),
      pdfVersion: version,
    );
  }
}
