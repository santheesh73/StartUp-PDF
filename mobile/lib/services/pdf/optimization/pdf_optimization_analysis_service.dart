import 'dart:convert';

import '../parser/pdf_models.dart';

class MobileOptimizationOpportunity {
  final String category;
  final String impact;
  final int estimatedSavingsBytes;
  final String description;
  final String recommendation;

  const MobileOptimizationOpportunity({
    required this.category,
    required this.impact,
    required this.estimatedSavingsBytes,
    required this.description,
    required this.recommendation,
  });
}

class MobileOptimizationAnalysis {
  final int fileSizeBytes;
  final int pageCount;
  final int imageCount;
  final int estimatedImageBytes;
  final int fontCount;
  final int streamCount;
  final int uncompressedStreamCount;
  final bool hasSignatures;
  final List<MobileOptimizationOpportunity> opportunities;
  final String summary;

  const MobileOptimizationAnalysis({
    required this.fileSizeBytes,
    required this.pageCount,
    required this.imageCount,
    required this.estimatedImageBytes,
    required this.fontCount,
    required this.streamCount,
    required this.uncompressedStreamCount,
    required this.hasSignatures,
    required this.opportunities,
    required this.summary,
  });
}

class PdfOptimizationAnalysisService {
  const PdfOptimizationAnalysisService();

  /// Performs offline structural resource breakdown and optimization assessment.
  MobileOptimizationAnalysis analyze(ParsedPdfDocument doc) {
    final fileSizeBytes = doc.rawBytes.length;
    final pageCount = doc.pageCount;
    final text = latin1.decode(doc.rawBytes, allowInvalid: true);

    int streamCount = 0;
    int uncompressedStreams = 0;
    int imageCount = 0;
    int estimatedImageBytes = 0;
    int fontCount = 0;

    for (final obj in doc.objects.values) {
      if (obj.value is PdfStream) {
        streamCount++;
        final stream = obj.value as PdfStream;
        final d = stream.dictionary;
        if (d['Filter'] == null) {
          uncompressedStreams++;
        }
        final sub = d['Subtype'];
        if (sub is PdfName && sub.cleanName == 'Image') {
          imageCount++;
          estimatedImageBytes += stream.bytes.length;
        }
      } else if (obj.value is PdfDictionary) {
        final d = obj.value as PdfDictionary;
        final type = d['Type'];
        if (type is PdfName && type.cleanName == 'Font') {
          fontCount++;
        }
      }
    }

    final hasSigs = text.contains('/Type /Sig') ||
        text.contains('/Type/Sig') ||
        text.contains('/ByteRange');

    final List<MobileOptimizationOpportunity> opportunities = [];

    if (uncompressedStreams > 0) {
      opportunities.add(
        MobileOptimizationOpportunity(
          category: 'Streams',
          impact: uncompressedStreams > 2 ? 'High' : 'Medium',
          estimatedSavingsBytes: uncompressedStreams * 2048,
          description:
              'Found $uncompressedStreams uncompressed stream object(s).',
          recommendation:
              'Compress all uncompressed streams using Flate deflate encoding.',
        ),
      );
    }

    if (imageCount > 0 && estimatedImageBytes > 0) {
      opportunities.add(
        MobileOptimizationOpportunity(
          category: 'Images',
          impact: estimatedImageBytes > 100000 ? 'High' : 'Medium',
          estimatedSavingsBytes: (estimatedImageBytes * 0.35).toInt(),
          description:
              'Document contains $imageCount image(s) taking ~${estimatedImageBytes ~/ 1024} KB.',
          recommendation:
              'Downsample high-DPI images and apply optimized compression.',
        ),
      );
    }

    if (hasSigs) {
      opportunities.add(
        const MobileOptimizationOpportunity(
          category: 'Signatures',
          impact: 'Notice',
          estimatedSavingsBytes: 0,
          description: 'Document contains digital signatures.',
          recommendation:
              'Stream compression will invalidate cryptographic signatures.',
        ),
      );
    }

    final totalSavings =
        opportunities.fold<int>(0, (sum, o) => sum + o.estimatedSavingsBytes);
    final summary = totalSavings > 5000
        ? 'Document can be optimized by an estimated ${totalSavings ~/ 1024} KB.'
        : 'Document is already reasonably well compressed.';

    return MobileOptimizationAnalysis(
      fileSizeBytes: fileSizeBytes,
      pageCount: pageCount,
      imageCount: imageCount,
      estimatedImageBytes: estimatedImageBytes,
      fontCount: fontCount,
      streamCount: streamCount,
      uncompressedStreamCount: uncompressedStreams,
      hasSignatures: hasSigs,
      opportunities: opportunities,
      summary: summary,
    );
  }
}
