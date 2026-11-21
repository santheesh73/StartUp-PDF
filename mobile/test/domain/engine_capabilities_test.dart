import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/domain/models/engine_capabilities.dart';
import 'package:startup_pdf_mobile/services/pdf/adapters/dart_pdf_engine.dart';

void main() {
  group('Engine Capabilities & Declarations Tests', () {
    late DartPdfEngine engine;

    setUp(() {
      engine = DartPdfEngine();
    });

    test('Engine declares correct metadata and identity', () {
      expect(engine.engineName, contains('Startup-PDF Dart Engine'));
      expect(engine.isReady, isFalse);
      engine.initialize();
      expect(engine.isReady, isTrue);
    });

    test('Engine supports core Phase 4 and Phase 5 offline tools', () {
      expect(engine.supportsTool('merge-pdf'), isTrue);
      expect(engine.supportsTool('split-pdf'), isTrue);
      expect(engine.supportsTool('extract-pages'), isTrue);
      expect(engine.supportsTool('remove-pages'), isTrue);
      expect(engine.supportsTool('rotate-pdf'), isTrue);
      expect(engine.supportsTool('organize-pages'), isTrue);
      // Phase 5 tools
      expect(engine.supportsTool('page-numbers'), isTrue);
      expect(engine.supportsTool('watermark'), isTrue);
      expect(engine.supportsTool('crop-pdf'), isTrue);
      expect(engine.supportsTool('jpg-to-pdf'), isTrue);
      expect(engine.supportsTool('pdf-to-jpg'), isTrue);
      expect(engine.supportsTool('compress-pdf'), isTrue);
      expect(engine.supportsTool('scan-to-pdf'), isTrue);
      // Phase 11 tools
      expect(engine.supportsTool('edit-pdf'), isTrue);
      expect(engine.supportsTool('pdf-forms'), isTrue);
    });

    test('Engine honestly rejects unsupported tools with documented reasons',
        () {
      expect(engine.supportsTool('repair-pdf'), isFalse);
      expect(engine.supportsTool('ocr-pdf'), isFalse);
      expect(engine.supportsTool('word-to-pdf'), isFalse);
      expect(engine.supportsTool('ai-summarizer'), isFalse);

      final caps = engine.capabilities;
      expect(caps.unsupportedReason('repair-pdf'), contains('Phase 6'));
      expect(caps.unsupportedReason('ocr-pdf'), contains('Phase 6'));
      expect(caps.unsupportedReason('word-to-pdf'), contains('not supported'));
    });

    test('Engine capability enum matching', () {
      expect(engine.supportsCapability(EngineCapability.inspection), isTrue);
      expect(engine.supportsCapability(EngineCapability.merge), isTrue);
      expect(engine.supportsCapability(EngineCapability.split), isTrue);
      expect(engine.supportsCapability(EngineCapability.extractPages), isTrue);
      expect(engine.supportsCapability(EngineCapability.removePages), isTrue);
      expect(engine.supportsCapability(EngineCapability.rotatePages), isTrue);
      expect(engine.supportsCapability(EngineCapability.organizePages), isTrue);
      expect(engine.supportsCapability(EngineCapability.encryptionDetection),
          isTrue);
      expect(
          engine.supportsCapability(EngineCapability.outputValidation), isTrue);
      // Phase 11 capabilities
      expect(engine.supportsCapability(EngineCapability.editPdf), isTrue);
      expect(engine.supportsCapability(EngineCapability.pdfForms), isTrue);
      expect(engine.supportsCapability(EngineCapability.documentIntelligence),
          isTrue);
      expect(
          engine.supportsCapability(EngineCapability.metadataEditing), isTrue);
      expect(engine.supportsCapability(EngineCapability.documentValidation),
          isTrue);

      // Honest declaration: pure Dart engine does not include a native rasterizer
      expect(engine.supportsCapability(EngineCapability.rendering), isFalse);
    });
  });
}
