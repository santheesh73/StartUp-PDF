import 'dart:convert';
import 'dart:typed_data';

import '../../../core/errors/app_error.dart';
import '../../../core/utilities/result.dart';
import '../parser/pdf_models.dart';
import '../parser/pdf_writer.dart';

class MobileAccessibilityFinding {
  final String id;
  final String category;
  final String severity; // 'error', 'warning', 'info'
  final String message;
  final String remediation;

  const MobileAccessibilityFinding({
    required this.id,
    required this.category,
    required this.severity,
    required this.message,
    required this.remediation,
  });
}

class MobileAccessibilityReport {
  final bool isTagged;
  final bool hasTitle;
  final String? title;
  final bool hasLanguage;
  final String? language;
  final int headingCount;
  final int imageCount;
  final int imagesWithAltText;
  final int formFieldCount;
  final int formFieldsWithLabels;
  final int overallScore;
  final String complianceEstimate;
  final List<MobileAccessibilityFinding> findings;

  const MobileAccessibilityReport({
    required this.isTagged,
    required this.hasTitle,
    this.title,
    required this.hasLanguage,
    this.language,
    required this.headingCount,
    required this.imageCount,
    required this.imagesWithAltText,
    required this.formFieldCount,
    required this.formFieldsWithLabels,
    required this.overallScore,
    required this.complianceEstimate,
    required this.findings,
  });
}

class PdfAccessibilityService {
  const PdfAccessibilityService();

  /// Inspects PDF structure, metadata, headings, images, and forms for accessibility.
  MobileAccessibilityReport inspect(ParsedPdfDocument doc) {
    final text = latin1.decode(doc.rawBytes, allowInvalid: true);
    final List<MobileAccessibilityFinding> findings = [];

    // 1. Tagged PDF
    final hasMarkInfo =
        text.contains('/Marked true') || text.contains('/MarkInfo');
    final hasStructTree = text.contains('/StructTreeRoot');
    final isTagged = hasMarkInfo && hasStructTree;

    findings.add(
      MobileAccessibilityFinding(
        id: 'ACC-01',
        category: 'Structure',
        severity: isTagged ? 'info' : 'error',
        message: isTagged
            ? 'Document contains logical structure tree (/StructTreeRoot).'
            : 'Document is not a Tagged PDF. Lacks structural tagging.',
        remediation:
            'Structure elements are required for screen reader accessibility.',
      ),
    );

    // 2. Title
    String? title;
    bool hasTitle = false;
    if (doc.infoRef != null &&
        doc.objects.containsKey(doc.infoRef!.objNumber)) {
      final infoObj = doc.objects[doc.infoRef!.objNumber]!;
      if (infoObj.value is PdfDictionary) {
        final infoDict = infoObj.value as PdfDictionary;
        final t = infoDict['Title'];
        if (t is PdfString && t.value.trim().isNotEmpty) {
          title = t.value.trim();
          hasTitle = true;
        }
      }
    }

    findings.add(
      MobileAccessibilityFinding(
        id: 'ACC-02',
        category: 'Metadata',
        severity: hasTitle ? 'info' : 'error',
        message: hasTitle
            ? "Document title is set: '$title'."
            : 'Document lacks a descriptive Title in /Info dictionary.',
        remediation: 'Set a clear, descriptive title summarizing the document.',
      ),
    );

    // 3. Language (/Lang)
    String? language;
    bool hasLang = false;
    if (doc.catalogRef != null &&
        doc.objects.containsKey(doc.catalogRef!.objNumber)) {
      final catObj = doc.objects[doc.catalogRef!.objNumber]!;
      if (catObj.value is PdfDictionary) {
        final catDict = catObj.value as PdfDictionary;
        final l = catDict['Lang'];
        if (l is PdfString && l.value.trim().isNotEmpty) {
          language = l.value.trim();
          hasLang = true;
        }
      }
    }

    findings.add(
      MobileAccessibilityFinding(
        id: 'ACC-03',
        category: 'Language',
        severity: hasLang ? 'info' : 'warning',
        message: hasLang
            ? "Document natural language is specified: '$language'."
            : 'Document lacks a natural language identifier (/Lang) in Catalog.',
        remediation:
            'Specify the primary document language (e.g., en-US, es, fr).',
      ),
    );

    // 4. Headings
    int headingCount = 0;
    for (final match in RegExp(r'/(H[1-6]|Heading)\b').allMatches(text)) {
      headingCount++;
    }
    findings.add(
      MobileAccessibilityFinding(
        id: 'ACC-04',
        category: 'Structure',
        severity: headingCount > 0 ? 'info' : 'warning',
        message: headingCount > 0
            ? 'Detected $headingCount structural heading element(s).'
            : 'No heading tags (H1-H6) detected.',
        remediation:
            'Add heading hierarchy to allow assistive tech navigation.',
      ),
    );

    // 5. Images and Alt text
    int imageCount = 0;
    int altCount = 0;
    for (final obj in doc.objects.values) {
      if (obj.value is PdfStream) {
        final stream = obj.value as PdfStream;
        final sub = stream.dictionary['Subtype'];
        if (sub is PdfName && sub.cleanName == 'Image') {
          imageCount++;
          if (stream.dictionary['Alt'] != null) {
            altCount++;
          }
        }
      }
    }

    if (imageCount > 0) {
      findings.add(
        MobileAccessibilityFinding(
          id: 'ACC-05',
          category: 'AlternativeText',
          severity: altCount >= imageCount ? 'info' : 'error',
          message: altCount >= imageCount
              ? 'All $imageCount image(s) have alternative text.'
              : '${imageCount - altCount} of $imageCount image(s) lack /Alt descriptions.',
          remediation:
              'Provide alternative text describing informative graphics.',
        ),
      );
    }

    // 6. Form Field Tooltips (/TU)
    int formCount = 0;
    int tuCount = 0;
    for (final obj in doc.objects.values) {
      if (obj.value is PdfDictionary) {
        final d = obj.value as PdfDictionary;
        if (d['FT'] != null) {
          formCount++;
          if (d['TU'] != null) tuCount++;
        }
      }
    }

    if (formCount > 0) {
      findings.add(
        MobileAccessibilityFinding(
          id: 'ACC-06',
          category: 'Forms',
          severity: tuCount >= formCount ? 'info' : 'error',
          message: tuCount >= formCount
              ? 'All $formCount form field(s) have accessible tooltips (/TU).'
              : '${formCount - tuCount} of $formCount form field(s) lack accessible tooltips.',
          remediation: 'Add descriptive /TU labels for screen readers.',
        ),
      );
    }

    // Calculate score
    int score = 0;
    if (isTagged) score += 30;
    if (hasTitle) score += 20;
    if (hasLang) score += 15;
    if (headingCount > 0) score += 15;
    if (imageCount == 0 || altCount >= imageCount) score += 10;
    if (formCount == 0 || tuCount >= formCount) score += 10;

    final estimate = score >= 85
        ? 'Substantially compliant'
        : (score >= 50 ? 'Partially compliant' : 'Non-compliant');

    return MobileAccessibilityReport(
      isTagged: isTagged,
      hasTitle: hasTitle,
      title: title,
      hasLanguage: hasLang,
      language: language,
      headingCount: headingCount,
      imageCount: imageCount,
      imagesWithAltText: altCount,
      formFieldCount: formCount,
      formFieldsWithLabels: tuCount,
      overallScore: score,
      complianceEstimate: estimate,
      findings: findings,
    );
  }

  /// Non-destructively remediates missing title, language, or form field labels.
  Result<Uint8List, AppError> remediate(
    ParsedPdfDocument doc, {
    String? title,
    String? language,
    Map<String, String>? formFieldLabels,
  }) {
    final List<PdfIndirectObject> updatedObjects = [];

    // 1. Remediate Title in /Info
    PdfIndirectRef? infoRef = doc.infoRef;
    if (title != null && title.trim().isNotEmpty) {
      if (doc.infoRef != null &&
          doc.objects.containsKey(doc.infoRef!.objNumber)) {
        final infoObj = doc.objects[doc.infoRef!.objNumber]!;
        if (infoObj.value is PdfDictionary) {
          final updatedDict = (infoObj.value as PdfDictionary)
              .set('Title', PdfString(title.trim()));
          updatedObjects.add(
            PdfIndirectObject(
              objNumber: infoObj.objNumber,
              generation: infoObj.generation,
              value: updatedDict,
            ),
          );
        }
      } else {
        // Create new Info dictionary
        final maxObj =
            doc.objects.keys.fold<int>(0, (m, id) => id > m ? id : m);
        final newInfoId = maxObj + 1;
        infoRef = PdfIndirectRef(newInfoId, 0);
        updatedObjects.add(
          PdfIndirectObject(
            objNumber: newInfoId,
            generation: 0,
            value: PdfDictionary({'Title': PdfString(title.trim())}),
          ),
        );
      }
    }

    // 2. Remediate Language in Catalog
    if (language != null &&
        language.trim().isNotEmpty &&
        doc.catalogRef != null) {
      final catObj = doc.objects[doc.catalogRef!.objNumber];
      if (catObj != null && catObj.value is PdfDictionary) {
        final updatedCat = (catObj.value as PdfDictionary)
            .set('Lang', PdfString(language.trim()));
        updatedObjects.add(
          PdfIndirectObject(
            objNumber: catObj.objNumber,
            generation: catObj.generation,
            value: updatedCat,
          ),
        );
      }
    }

    // 3. Remediate Form Field Labels
    if (formFieldLabels != null && formFieldLabels.isNotEmpty) {
      for (final obj in doc.objects.values) {
        if (obj.value is PdfDictionary) {
          final dict = obj.value as PdfDictionary;
          if (dict['FT'] != null && dict['T'] is PdfString) {
            final fieldName = (dict['T'] as PdfString).value;
            if (formFieldLabels.containsKey(fieldName)) {
              final newLabel = formFieldLabels[fieldName]!;
              final updatedField = dict.set('TU', PdfString(newLabel));
              updatedObjects.add(
                PdfIndirectObject(
                  objNumber: obj.objNumber,
                  generation: obj.generation,
                  value: updatedField,
                ),
              );
            }
          }
        }
      }
    }

    final writer = PdfWriter(
      baseBytes: doc.rawBytes,
      updatedObjects: updatedObjects,
      catalogRef: doc.catalogRef,
      infoRef: infoRef,
    );

    return Success(writer.write());
  }
}
