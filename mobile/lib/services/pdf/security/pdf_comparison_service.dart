import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import '../../../domain/models/pdf_comparison_models.dart';
import '../parser/pdf_parser.dart';
import '../parser/pdf_types.dart';

class PdfComparisonService {
  const PdfComparisonService();

  /// Extracts text lines from a page's content streams.
  List<String> extractTextLinesFromPage(
      ParsedPdfDocument doc, ParsedPdfPage page) {
    final contentsObj = doc.resolve(page.dictionary.get('Contents'));
    final List<Uint8List> streamBytesList = [];

    if (contentsObj is PdfStream) {
      streamBytesList.add(contentsObj.bytes);
    } else if (contentsObj is PdfArray) {
      for (final item in contentsObj.items) {
        final resolved = doc.resolve(item);
        if (resolved is PdfStream) {
          streamBytesList.add(resolved.bytes);
        }
      }
    }

    if (streamBytesList.isEmpty) return [];

    final buffer = StringBuffer();
    for (final bytes in streamBytesList) {
      final rawStr = latin1.decode(bytes, allowInvalid: true);

      // Look for text operators: (...) Tj, (...) ', or [...] TJ
      final tjRegex = RegExp(r'\((.*?)\)\s*(?:Tj|\x27)');
      for (final match in tjRegex.allMatches(rawStr)) {
        buffer.writeln(match.group(1));
      }

      final arrayTjRegex = RegExp(r'\[(.*?)\]\s*TJ');
      for (final match in arrayTjRegex.allMatches(rawStr)) {
        final inner = match.group(1) ?? '';
        final innerStrings = RegExp(r'\((.*?)\)').allMatches(inner);
        final line = innerStrings.map((m) => m.group(1) ?? '').join('');
        if (line.isNotEmpty) {
          buffer.writeln(line);
        }
      }
    }

    final fullText = buffer.toString().trim();
    if (fullText.isEmpty) return [];

    return fullText
        .split('\n')
        .map((l) => l.trim())
        .where((l) => l.isNotEmpty)
        .toList();
  }

  /// Compares two parsed PDF documents.
  DocumentComparisonReport compareDocuments(
    ParsedPdfDocument doc1,
    ParsedPdfDocument doc2,
  ) {
    final doc1Pages = doc1.pages;
    final doc2Pages = doc2.pages;
    final maxPages = math.max(doc1Pages.length, doc2Pages.length);

    int identicalPages = 0;
    int modifiedPages = 0;
    int addedPages = 0;
    int removedPages = 0;
    double totalSimilarityAcc = 0.0;

    final pageComparisons = <PageComparisonResult>[];

    for (int i = 0; i < maxPages; i++) {
      final hasDoc1 = i < doc1Pages.length;
      final hasDoc2 = i < doc2Pages.length;

      if (hasDoc1 && !hasDoc2) {
        // Page removed in doc2
        removedPages++;
        pageComparisons.add(
          PageComparisonResult(
            pageNumberDoc1: i + 1,
            pageNumberDoc2: null,
            status: PageComparisonStatus.removed,
            similarityPercent: 0.0,
            textDifferencesCount: 1,
            textDiffs: [
              TextDiffChunk(
                diffType: DiffType.removed,
                oldText: 'Page ${i + 1} removed in revised document',
                lineIndex: 0,
              ),
            ],
            dimensionDiff: const DimensionDiff(
              hasDimensionChange: true,
              doc1Width: 0,
              doc1Height: 0,
              doc2Width: 0,
              doc2Height: 0,
              doc1Rotation: 0,
              doc2Rotation: 0,
              deltaWidth: 0,
              deltaHeight: 0,
            ),
          ),
        );
        continue;
      }

      if (!hasDoc1 && hasDoc2) {
        // Page added in doc2
        addedPages++;
        pageComparisons.add(
          PageComparisonResult(
            pageNumberDoc1: null,
            pageNumberDoc2: i + 1,
            status: PageComparisonStatus.added,
            similarityPercent: 0.0,
            textDifferencesCount: 1,
            textDiffs: [
              TextDiffChunk(
                diffType: DiffType.added,
                newText: 'Page ${i + 1} added in revised document',
                lineIndex: 0,
              ),
            ],
            dimensionDiff: const DimensionDiff(
              hasDimensionChange: true,
              doc1Width: 0,
              doc1Height: 0,
              doc2Width: 0,
              doc2Height: 0,
              doc1Rotation: 0,
              doc2Rotation: 0,
              deltaWidth: 0,
              deltaHeight: 0,
            ),
          ),
        );
        continue;
      }

      // Both documents contain page i
      final page1 = doc1Pages[i];
      final page2 = doc2Pages[i];

      final lines1 = extractTextLinesFromPage(doc1, page1);
      final lines2 = extractTextLinesFromPage(doc2, page2);

      // Dimensions
      final dimDiff = _compareDimensions(doc1, page1, doc2, page2);

      // Line-by-line diffing
      final diffChunks = <TextDiffChunk>[];
      int matchingLines = 0;
      final maxLines = math.max(lines1.length, lines2.length);

      for (int l = 0; l < maxLines; l++) {
        if (l < lines1.length && l < lines2.length) {
          if (lines1[l] == lines2[l]) {
            matchingLines++;
            diffChunks.add(
              TextDiffChunk(
                diffType: DiffType.equal,
                oldText: lines1[l],
                newText: lines2[l],
                lineIndex: l,
              ),
            );
          } else {
            diffChunks.add(
              TextDiffChunk(
                diffType: DiffType.modified,
                oldText: lines1[l],
                newText: lines2[l],
                lineIndex: l,
              ),
            );
          }
        } else if (l < lines1.length) {
          diffChunks.add(
            TextDiffChunk(
              diffType: DiffType.removed,
              oldText: lines1[l],
              lineIndex: l,
            ),
          );
        } else {
          diffChunks.add(
            TextDiffChunk(
              diffType: DiffType.added,
              newText: lines2[l],
              lineIndex: l,
            ),
          );
        }
      }

      double pageSimilarity = 100.0;
      if (lines1.isNotEmpty || lines2.isNotEmpty) {
        final totalLines = lines1.length + lines2.length;
        pageSimilarity = ((2.0 * matchingLines) / totalLines) * 100.0;
        if (dimDiff.hasDimensionChange && pageSimilarity > 95.0) {
          pageSimilarity = 95.0; // slight penalty for dimension skew
        }
      } else if (dimDiff.hasDimensionChange) {
        pageSimilarity = 90.0;
      }

      final isIdentical = pageSimilarity >= 99.9 && !dimDiff.hasDimensionChange;
      if (isIdentical) {
        identicalPages++;
      } else {
        modifiedPages++;
      }

      totalSimilarityAcc += pageSimilarity;

      pageComparisons.add(
        PageComparisonResult(
          pageNumberDoc1: i + 1,
          pageNumberDoc2: i + 1,
          status: isIdentical
              ? PageComparisonStatus.identical
              : PageComparisonStatus.modified,
          similarityPercent: double.parse(pageSimilarity.toStringAsFixed(1)),
          textDifferencesCount:
              diffChunks.where((c) => c.diffType != DiffType.equal).length,
          textDiffs: diffChunks,
          dimensionDiff: dimDiff,
        ),
      );
    }

    final overallSimilarity = maxPages > 0
        ? double.parse((totalSimilarityAcc / maxPages).toStringAsFixed(1))
        : 100.0;

    String summary;
    if (overallSimilarity >= 99.9 && doc1Pages.length == doc2Pages.length) {
      summary =
          'Documents are identical in structure, text content, and layout.';
    } else {
      summary =
          'Comparison identified $modifiedPages modified, $addedPages added, and $removedPages removed pages ($overallSimilarity% similarity).';
    }

    return DocumentComparisonReport(
      doc1PageCount: doc1Pages.length,
      doc2PageCount: doc2Pages.length,
      identicalPagesCount: identicalPages,
      modifiedPagesCount: modifiedPages,
      addedPagesCount: addedPages,
      removedPagesCount: removedPages,
      overallSimilarityPercent: overallSimilarity,
      pages: pageComparisons,
      summary: summary,
    );
  }

  /// Generates a clean, printable ISO 32000-1 comparison report document.
  Uint8List generateComparisonReportPdf(
    DocumentComparisonReport report, {
    String doc1Filename = 'Original.pdf',
    String doc2Filename = 'Revised.pdf',
  }) {
    final buffer = BytesBuilder();
    buffer.add(utf8.encode('%PDF-1.7\n%\xFF\xFF\xFF\xFF\n'));

    final offsets = <int>[];

    // Stream lines
    final streamLines = <String>[
      'BT',
      '/F1 18 Tf',
      '50 740 Td (PDF Comparison Report) Tj',
      '/F1 11 Tf',
      '0 -24 Td (Original Document: $doc1Filename (${report.doc1PageCount} pages)) Tj',
      '0 -18 Td (Revised Document: $doc2Filename (${report.doc2PageCount} pages)) Tj',
      '0 -18 Td (Overall Similarity Score: ${report.overallSimilarityPercent}%) Tj',
      '0 -18 Td (Summary: ${report.summary}) Tj',
      '/F1 13 Tf',
      '0 -28 Td (Page-by-Page Audit Summary) Tj',
      '/F1 10 Tf',
    ];

    for (final p in report.pages.take(15)) {
      final p1Str = p.pageNumberDoc1 != null ? '${p.pageNumberDoc1}' : '-';
      final p2Str = p.pageNumberDoc2 != null ? '${p.pageNumberDoc2}' : '-';
      final statusStr = p.status.name.toUpperCase();
      final lineStr =
          'Page $p1Str -> $p2Str | Status: $statusStr | Similarity: ${p.similarityPercent}% | Diffs: ${p.textDifferencesCount}';
      streamLines.add('0 -16 Td ($lineStr) Tj');
    }

    streamLines.add('ET');
    final streamBytes = utf8.encode(streamLines.join('\n'));

    // Obj 1: Catalog
    offsets.add(buffer.length);
    buffer.add(
        utf8.encode('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n'));

    // Obj 2: Pages root
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
        '2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n'));

    // Obj 3: Page
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
      '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n',
    ));

    // Obj 4: Content stream
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
      '4 0 obj\n<< /Length ${streamBytes.length} >>\nstream\n',
    ));
    buffer.add(streamBytes);
    buffer.add(utf8.encode('\nendstream\nendobj\n'));

    // Obj 5: Font F1
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
      '5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
    ));

    // Obj 6: Info
    offsets.add(buffer.length);
    buffer.add(utf8.encode(
      '6 0 obj\n<< /Title (Comparison Report) /Author (Startup-PDF Offline Engine) >>\nendobj\n',
    ));

    // XRef
    final xrefOffset = buffer.length;
    buffer.add(utf8.encode('xref\n0 7\n0000000000 65535 f \n'));
    for (int i = 0; i < offsets.length; i++) {
      final off = offsets[i].toString().padLeft(10, '0');
      buffer.add(utf8.encode('$off 00000 n \n'));
    }

    buffer.add(utf8.encode(
      'trailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R >>\nstartxref\n$xrefOffset\n%%EOF\n',
    ));

    return buffer.toBytes();
  }

  DimensionDiff _compareDimensions(
    ParsedPdfDocument doc1,
    ParsedPdfPage page1,
    ParsedPdfDocument doc2,
    ParsedPdfPage page2,
  ) {
    double w1 = 612.0, h1 = 792.0;
    double w2 = 612.0, h2 = 792.0;
    int r1 = 0, r2 = 0;

    final mb1 = doc1.resolve(page1.dictionary.get('MediaBox'));
    if (mb1 is PdfArray && mb1.items.length >= 4) {
      final w = doc1.resolve(mb1.items[2]);
      final h = doc1.resolve(mb1.items[3]);
      if (w is PdfNumber) w1 = w.value.toDouble();
      if (h is PdfNumber) h1 = h.value.toDouble();
    }

    final mb2 = doc2.resolve(page2.dictionary.get('MediaBox'));
    if (mb2 is PdfArray && mb2.items.length >= 4) {
      final w = doc2.resolve(mb2.items[2]);
      final h = doc2.resolve(mb2.items[3]);
      if (w is PdfNumber) w2 = w.value.toDouble();
      if (h is PdfNumber) h2 = h.value.toDouble();
    }

    final rot1 = doc1.resolve(page1.dictionary.get('Rotate'));
    if (rot1 is PdfNumber) r1 = rot1.value.toInt();

    final rot2 = doc2.resolve(page2.dictionary.get('Rotate'));
    if (rot2 is PdfNumber) r2 = rot2.value.toInt();

    final deltaW = (w2 - w1).abs();
    final deltaH = (h2 - h1).abs();
    final hasDimChange = deltaW > 0.5 || deltaH > 0.5 || r1 != r2;

    return DimensionDiff(
      hasDimensionChange: hasDimChange,
      doc1Width: w1,
      doc1Height: h1,
      doc2Width: w2,
      doc2Height: h2,
      doc1Rotation: r1,
      doc2Rotation: r2,
      deltaWidth: deltaW,
      deltaHeight: deltaH,
    );
  }
}
