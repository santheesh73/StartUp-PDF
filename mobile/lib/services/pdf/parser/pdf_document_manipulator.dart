import 'dart:typed_data';
import '../../../core/errors/app_error.dart';
import '../../../core/result/result.dart';
import '../../../domain/models/page_range.dart';
import 'pdf_parser.dart';
import 'pdf_types.dart';
import 'pdf_writer.dart';

/// Core PDF document manipulator performing ISO 32000-1 transformations.
class PdfDocumentManipulator {
  const PdfDocumentManipulator();

  /// Merge multiple parsed PDF documents into a single cohesive document.
  Result<Uint8List, AppError> merge(List<ParsedPdfDocument> documents) {
    if (documents.isEmpty) {
      return const Failure(
        InvalidInputError(
            message: 'At least one PDF document is required for merge.'),
      );
    }
    if (documents.length == 1) {
      return const Failure(
        InvalidInputError(
            message: 'Merge operation requires at least 2 PDF documents.'),
      );
    }

    int currentObjId = 1;
    final List<PdfIndirectObject> mergedObjects = [];
    final List<PdfIndirectRef> allPageRefs = [];

    // Allocate Pages and Catalog object IDs upfront
    final pagesObjId = currentObjId++;
    final catalogObjId = currentObjId++;
    final infoObjId = currentObjId++;

    final pagesRef = PdfIndirectRef(pagesObjId);
    final catalogRef = PdfIndirectRef(catalogObjId);
    final infoRef = PdfIndirectRef(infoObjId);

    // Process each document and renumber its objects
    for (final doc in documents) {
      final Map<int, int> idMap = {};
      // Map all existing object numbers to new unique IDs
      for (final oldId in doc.objects.keys) {
        idMap[oldId] = currentObjId++;
      }

      // Remap indirect objects
      for (final entry in doc.objects.entries) {
        final oldObj = entry.value;
        final newId = idMap[entry.key]!;

        // Do not include old catalog or old pages root
        if (doc.catalogRef?.objNumber == entry.key) continue;
        if (oldObj.value is PdfDictionary) {
          final dict = oldObj.value as PdfDictionary;
          final typeObj = dict['Type'];
          if (typeObj is PdfName && typeObj.cleanName == 'Pages') continue;
        }

        // Remap internal references
        var remappedValue = _remapReferences(oldObj.value, idMap);

        // If this is a page object, update its /Parent to point to our new unified /Pages
        if (remappedValue is PdfDictionary) {
          final typeObj = remappedValue['Type'];
          if (typeObj is PdfName && typeObj.cleanName == 'Page') {
            var updated = remappedValue.set('Parent', pagesRef);
            final matchingPage = doc.pages.cast<PdfPageNode?>().firstWhere(
                  (p) => p?.pageRef.objNumber == entry.key,
                  orElse: () => null,
                );
            if (matchingPage != null) {
              if (!updated.containsKey('MediaBox')) {
                updated = updated.set(
                  'MediaBox',
                  PdfArray([
                    const PdfNumber.integer(0),
                    const PdfNumber.integer(0),
                    PdfNumber(matchingPage.geometry.width),
                    PdfNumber(matchingPage.geometry.height),
                  ]),
                );
              }
              if (!updated.containsKey('Rotate') &&
                  matchingPage.geometry.rotation != 0) {
                updated = updated.set(
                  'Rotate',
                  PdfNumber.integer(matchingPage.geometry.rotation),
                );
              }
            }
            remappedValue = updated;
          }
        }

        mergedObjects.add(
          PdfIndirectObject(
            objNumber: newId,
            genNumber: 0,
            value: remappedValue,
          ),
        );
      }

      // Collect remapped page references in sequential order
      for (final page in doc.pages) {
        final newPageId = idMap[page.pageRef.objNumber];
        if (newPageId != null) {
          allPageRefs.add(PdfIndirectRef(newPageId));
        }
      }
    }

    if (allPageRefs.isEmpty) {
      return const Failure(
        PdfCorruptedError(
            message:
                'Failed to extract valid pages from source documents for merge.'),
      );
    }

    // Build unified /Pages object
    final pagesDict = PdfDictionary({
      'Type': const PdfName('Pages'),
      'Count': PdfNumber.integer(allPageRefs.length),
      'Kids': PdfArray(allPageRefs),
    });
    mergedObjects.add(
      PdfIndirectObject(
        objNumber: pagesObjId,
        genNumber: 0,
        value: pagesDict,
      ),
    );

    // Build unified /Catalog object
    final catalogDict = PdfDictionary({
      'Type': const PdfName('Catalog'),
      'Pages': pagesRef,
    });
    mergedObjects.add(
      PdfIndirectObject(
        objNumber: catalogObjId,
        genNumber: 0,
        value: catalogDict,
      ),
    );

    // Build /Info object
    const infoDict = PdfDictionary({
      'Producer': PdfString('Startup-PDF Engine (Offline Mobile)'),
      'Title': PdfString('Merged Document'),
    });
    mergedObjects.add(
      PdfIndirectObject(
        objNumber: infoObjId,
        genNumber: 0,
        value: infoDict,
      ),
    );

    final writer = PdfWriter(
      objects: mergedObjects,
      catalogRef: catalogRef,
      infoRef: infoRef,
    );

    return Success(writer.write());
  }

  /// Extract a subset of pages into a new standalone PDF document.
  Result<Uint8List, AppError> extractPages(
    ParsedPdfDocument doc,
    ValidatedPageRange pageRange,
  ) {
    if (pageRange.isEmpty) {
      return const Failure(
        InvalidInputError(message: 'Extracted page range cannot be empty.'),
      );
    }

    int currentObjId = 1;
    final pagesObjId = currentObjId++;
    final catalogObjId = currentObjId++;
    final infoObjId = currentObjId++;

    final pagesRef = PdfIndirectRef(pagesObjId);
    final catalogRef = PdfIndirectRef(catalogObjId);
    final infoRef = PdfIndirectRef(infoObjId);

    // Identify target page nodes
    final List<PdfPageNode> targetPages = [];
    for (final index in pageRange.zeroBasedIndices) {
      if (index >= 0 && index < doc.pages.length) {
        targetPages.add(doc.pages[index]);
      }
    }

    if (targetPages.isEmpty) {
      return const Failure(
        InvalidInputError(
            message: 'None of the requested page indices exist in document.'),
      );
    }

    // Find all transitive reachable objects from target pages
    final Set<int> reachableIds = {};
    for (final page in targetPages) {
      reachableIds.add(page.pageRef.objNumber);
      _findReachableObjects(page.pageRef.objNumber, doc.objects, reachableIds);
    }

    // Assign new IDs
    final Map<int, int> idMap = {};
    for (final oldId in reachableIds) {
      idMap[oldId] = currentObjId++;
    }

    final List<PdfIndirectObject> extractedObjects = [];
    final List<PdfIndirectRef> newPageRefs = [];

    for (final oldId in reachableIds) {
      final oldObj = doc.objects[oldId];
      if (oldObj == null) continue;

      var remappedValue = _remapReferences(oldObj.value, idMap);

      if (remappedValue is PdfDictionary) {
        final typeObj = remappedValue['Type'];
        if (typeObj is PdfName && typeObj.cleanName == 'Page') {
          var updated = remappedValue.set('Parent', pagesRef);
          final matchingPage = targetPages.cast<PdfPageNode?>().firstWhere(
                (p) => p?.pageRef.objNumber == oldId,
                orElse: () => null,
              );
          if (matchingPage != null) {
            if (!updated.containsKey('MediaBox')) {
              updated = updated.set(
                'MediaBox',
                PdfArray([
                  const PdfNumber.integer(0),
                  const PdfNumber.integer(0),
                  PdfNumber(matchingPage.geometry.width),
                  PdfNumber(matchingPage.geometry.height),
                ]),
              );
            }
            if (!updated.containsKey('Rotate') &&
                matchingPage.geometry.rotation != 0) {
              updated = updated.set(
                'Rotate',
                PdfNumber.integer(matchingPage.geometry.rotation),
              );
            }
          }
          remappedValue = updated;
        }
      }

      extractedObjects.add(
        PdfIndirectObject(
          objNumber: idMap[oldId]!,
          genNumber: 0,
          value: remappedValue,
        ),
      );
    }

    for (final page in targetPages) {
      final newPageId = idMap[page.pageRef.objNumber];
      if (newPageId != null) {
        newPageRefs.add(PdfIndirectRef(newPageId));
      }
    }

    // Build new /Pages object
    final pagesDict = PdfDictionary({
      'Type': const PdfName('Pages'),
      'Count': PdfNumber.integer(newPageRefs.length),
      'Kids': PdfArray(newPageRefs),
    });
    extractedObjects.add(
      PdfIndirectObject(
        objNumber: pagesObjId,
        genNumber: 0,
        value: pagesDict,
      ),
    );

    // Build new /Catalog object
    final catalogDict = PdfDictionary({
      'Type': const PdfName('Catalog'),
      'Pages': pagesRef,
    });
    extractedObjects.add(
      PdfIndirectObject(
        objNumber: catalogObjId,
        genNumber: 0,
        value: catalogDict,
      ),
    );

    // Build new /Info object
    final infoDict = PdfDictionary({
      'Producer': const PdfString('Startup-PDF Engine (Offline Mobile)'),
      'Title': PdfString(doc.metadata.title ?? 'Extracted Pages'),
    });
    extractedObjects.add(
      PdfIndirectObject(
        objNumber: infoObjId,
        genNumber: 0,
        value: infoDict,
      ),
    );

    final writer = PdfWriter(
      objects: extractedObjects,
      catalogRef: catalogRef,
      infoRef: infoRef,
    );

    return Success(writer.write());
  }

  /// Remove specified pages from document, ensuring at least one page remains.
  Result<Uint8List, AppError> removePages(
    ParsedPdfDocument doc,
    ValidatedPageRange pagesToRemove,
  ) {
    final validation = pagesToRemove.validateForRemoval();
    if (validation.isFailure) {
      return Failure(validation.errorOrNull!);
    }

    // Remaining pages = all indices not in pagesToRemove
    final remainingIndices = <int>[];
    for (int i = 0; i < doc.pageCount; i++) {
      if (!pagesToRemove.containsIndex(i)) {
        remainingIndices.add(i);
      }
    }

    final remainingRangeResult =
        ValidatedPageRange.fromIndices(remainingIndices, doc.pageCount);
    if (remainingRangeResult.isFailure) {
      return Failure(remainingRangeResult.errorOrNull!);
    }

    return extractPages(doc, remainingRangeResult.dataOrNull!);
  }

  /// Reorder/permute all pages in [doc] according to [newZeroBasedOrder].
  Result<Uint8List, AppError> reorderPages(
    ParsedPdfDocument doc,
    List<int> newZeroBasedOrder,
  ) {
    if (newZeroBasedOrder.length != doc.pageCount) {
      return Failure(
        InvalidInputError(
          message:
              'Reordered sequence must contain all ${doc.pageCount} pages (found ${newZeroBasedOrder.length}).',
          details: {
            'expected': doc.pageCount,
            'actual': newZeroBasedOrder.length
          },
        ),
      );
    }

    final set = newZeroBasedOrder.toSet();
    if (set.length != doc.pageCount ||
        set.any((i) => i < 0 || i >= doc.pageCount)) {
      return const Failure(
        InvalidInputError(
          message:
              'Reordered page sequence must be a valid permutation of all document pages without duplicates or out-of-bounds indices.',
        ),
      );
    }

    final rangeResult =
        ValidatedPageRange.sequence(newZeroBasedOrder, doc.pageCount);
    if (rangeResult.isFailure) {
      return Failure(rangeResult.errorOrNull!);
    }

    return extractPages(doc, rangeResult.dataOrNull!);
  }

  /// Rotate specified pages by a multiple of 90 degrees (90, 180, 270).
  Result<Uint8List, AppError> rotatePages(
    ParsedPdfDocument doc,
    ValidatedPageRange pageRange,
    int rotationDegrees,
  ) {
    final normalizedRotation = (rotationDegrees % 360 + 360) % 360;
    if (normalizedRotation % 90 != 0 || normalizedRotation == 0) {
      return const Failure(
        InvalidInputError(
            message:
                'Rotation degrees must be a multiple of 90 (e.g. 90, 180, 270).'),
      );
    }

    final targetPageObjIds = <int>{};
    for (final index in pageRange.zeroBasedIndices) {
      if (index >= 0 && index < doc.pages.length) {
        targetPageObjIds.add(doc.pages[index].pageRef.objNumber);
      }
    }

    final List<PdfIndirectObject> updatedObjects = [];

    for (final entry in doc.objects.entries) {
      final obj = entry.value;

      if (targetPageObjIds.contains(obj.objNumber) &&
          obj.value is PdfDictionary) {
        var pageDict = obj.value as PdfDictionary;
        int currentRot = 0;
        final matchingPage = doc.pages.cast<PdfPageNode?>().firstWhere(
              (p) => p?.pageRef.objNumber == obj.objNumber,
              orElse: () => null,
            );
        if (matchingPage != null) {
          currentRot = matchingPage.geometry.rotation;
        } else {
          final rotObj = pageDict['Rotate'];
          if (rotObj is PdfNumber) {
            currentRot = rotObj.toInt();
          }
        }
        final newRot = (currentRot + normalizedRotation) % 360;
        pageDict = pageDict.set('Rotate', PdfNumber.integer(newRot));

        updatedObjects.add(
          PdfIndirectObject(
            objNumber: obj.objNumber,
            genNumber: obj.genNumber,
            value: pageDict,
          ),
        );
      } else {
        updatedObjects.add(obj);
      }
    }

    final catalogRef = doc.catalogRef ?? const PdfIndirectRef(1);
    final writer = PdfWriter(
      objects: updatedObjects,
      catalogRef: catalogRef,
      infoRef: doc.infoRef,
      pdfVersion: doc.version,
    );

    return Success(writer.write());
  }

  void _findReachableObjects(
    int rootId,
    Map<int, PdfIndirectObject> objects,
    Set<int> reachableIds,
  ) {
    final rootObj = objects[rootId];
    if (rootObj == null) return;

    _scanForRefs(rootObj.value, (refId) {
      // Do not traverse back up to Pages root
      final candidateObj = objects[refId];
      if (candidateObj?.value is PdfDictionary) {
        final dict = candidateObj!.value as PdfDictionary;
        final typeObj = dict['Type'];
        if (typeObj is PdfName && typeObj.cleanName == 'Pages') {
          return;
        }
      }
      if (reachableIds.add(refId)) {
        _findReachableObjects(refId, objects, reachableIds);
      }
    });
  }

  void _scanForRefs(PdfObject obj, void Function(int refId) onRefFound) {
    if (obj is PdfIndirectRef) {
      onRefFound(obj.objNumber);
    } else if (obj is PdfArray) {
      for (final item in obj.items) {
        _scanForRefs(item, onRefFound);
      }
    } else if (obj is PdfDictionary) {
      for (final val in obj.entries.values) {
        _scanForRefs(val, onRefFound);
      }
    } else if (obj is PdfStream) {
      _scanForRefs(obj.dictionary, onRefFound);
    }
  }

  PdfObject _remapReferences(PdfObject obj, Map<int, int> idMap) {
    if (obj is PdfIndirectRef) {
      final newId = idMap[obj.objNumber];
      return newId != null ? PdfIndirectRef(newId, obj.genNumber) : obj;
    } else if (obj is PdfArray) {
      return PdfArray(
          obj.items.map((i) => _remapReferences(i, idMap)).toList());
    } else if (obj is PdfDictionary) {
      final updated = <String, PdfObject>{};
      for (final entry in obj.entries.entries) {
        updated[entry.key] = _remapReferences(entry.value, idMap);
      }
      return PdfDictionary(updated);
    } else if (obj is PdfStream) {
      final updatedDict =
          _remapReferences(obj.dictionary, idMap) as PdfDictionary;
      return PdfStream(dictionary: updatedDict, bytes: obj.bytes);
    }
    return obj;
  }
}
