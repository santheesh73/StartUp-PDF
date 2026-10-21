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

    test('Engine supports core Phase 4 offline tools', () {
      expect(engine.supportsTool('merge-pdf'), isTrue);
      expect(engine.supportsTool('split-pdf'), isTrue);
      expect(engine.supportsTool('extract-pages'), isTrue);
      expect(engine.supportsTool('remove-pages'), isTrue);
      expect(engine.supportsTool('rotate-pdf'), isTrue);
      expect(engine.supportsTool('organize-pages'), isTrue);
    });

    test('Engine honestly rejects unsupported tools with documented reasons',
        () {
      expect(engine.supportsTool('compress-pdf'), isFalse);
      expect(engine.supportsTool('ocr-pdf'), isFalse);
      expect(engine.supportsTool('word-to-pdf'), isFalse);
      expect(engine.supportsTool('ai-summarizer'), isFalse);

      final caps = engine.capabilities;
      expect(caps.unsupportedReason('compress-pdf'), contains('Phase 4'));
      expect(caps.unsupportedReason('ocr-pdf'), contains('Phase 5'));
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

      // Honest declaration: pure Dart engine does not include a native rasterizer
      expect(engine.supportsCapability(EngineCapability.rendering), isFalse);
    });
  });
}
