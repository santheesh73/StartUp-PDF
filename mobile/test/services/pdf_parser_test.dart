import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_lexer.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_parser.dart';
import 'package:startup_pdf_mobile/services/pdf/parser/pdf_types.dart';
import '../fixtures/sample_pdfs.dart';

void main() {
  group('PdfLexer Tokenization Tests', () {
    test('Tokenizes basic PDF literals, names, numbers, and strings', () {
      final input = utf8.encode(
          '/Catalog 42 -17 3.14 (Hello World) <48656C6C6F> true false null');
      final lexer = PdfLexer(input);

      final t1 = lexer.nextToken();
      expect(t1.type, equals(PdfTokenType.name));
      expect((t1.objectValue as PdfName).cleanName, equals('Catalog'));

      final t2 = lexer.nextToken();
      expect(t2.type, equals(PdfTokenType.number));
      expect((t2.objectValue as PdfNumber).toInt(), equals(42));

      final t3 = lexer.nextToken();
      expect(t3.type, equals(PdfTokenType.number));
      expect((t3.objectValue as PdfNumber).toInt(), equals(-17));

      final t4 = lexer.nextToken();
      expect(t4.type, equals(PdfTokenType.number));
      expect((t4.objectValue as PdfNumber).toDouble(), closeTo(3.14, 0.001));

      final t5 = lexer.nextToken();
      expect(t5.type, equals(PdfTokenType.string));
      expect((t5.objectValue as PdfString).value, equals('Hello World'));

      final t6 = lexer.nextToken();
      expect(t6.type, equals(PdfTokenType.string));
      expect((t6.objectValue as PdfString).value, equals('Hello'));

      final t7 = lexer.nextToken();
      expect(t7.type, equals(PdfTokenType.boolean));
      expect((t7.objectValue as PdfBoolean).value, isTrue);

      final t8 = lexer.nextToken();
      expect(t8.type, equals(PdfTokenType.boolean));
      expect((t8.objectValue as PdfBoolean).value, isFalse);

      final t9 = lexer.nextToken();
      expect(t9.type, equals(PdfTokenType.nullToken));
    });

    test('Skips PDF comments and whitespace correctly', () {
      final input = utf8
          .encode('   % This is a comment\n  /Type % another comment\r\n 123 ');
      final lexer = PdfLexer(input);

      final t1 = lexer.nextToken();
      expect(t1.type, equals(PdfTokenType.name));
      expect((t1.objectValue as PdfName).cleanName, equals('Type'));

      final t2 = lexer.nextToken();
      expect(t2.type, equals(PdfTokenType.number));
      expect((t2.objectValue as PdfNumber).toInt(), equals(123));
    });

    test('Tokenizes nested dictionaries and arrays', () {
      final input = utf8.encode('<< /Pages [ 1 0 R 2 0 R ] >>');
      final lexer = PdfLexer(input);

      expect(lexer.nextToken().type, equals(PdfTokenType.dictOpen));
      expect(lexer.nextToken().type, equals(PdfTokenType.name));
      expect(lexer.nextToken().type, equals(PdfTokenType.arrayOpen));
    });
  });

  group('PdfParser Document Parsing Tests', () {
    test('Parses valid single-page PDF fixture correctly', () {
      final bytes =
          SamplePdfFixtures.createSinglePagePdf(title: 'Contract Single Page');
      final parser = PdfParser(bytes);
      final result = parser.parse();

      expect(result.isSuccess, isTrue);
      final doc = result.dataOrNull!;
      expect(doc.version, equals('1.7'));
      expect(doc.pageCount, equals(1));
      expect(doc.isEncrypted, isFalse);
      expect(doc.metadata.title, equals('Contract Single Page'));

      final page = doc.pages.first;
      expect(page.geometry.width, equals(612.0));
      expect(page.geometry.height, equals(792.0));
      expect(page.geometry.rotation, equals(0));
      expect(page.geometry.isPortrait, isTrue);
    });

    test('Parses valid multi-page PDF with diverse page geometries', () {
      final bytes = SamplePdfFixtures.createMultiPagePdf(
        3,
        title: 'Multi-Page Test',
        author: 'Antigravity Architect',
        pageGeometries: [
          (width: 612.0, height: 792.0, rotation: 0),
          (width: 792.0, height: 612.0, rotation: 90),
          (width: 595.0, height: 842.0, rotation: 180), // A4
        ],
      );

      final parser = PdfParser(bytes);
      final result = parser.parse();

      expect(result.isSuccess, isTrue);
      final doc = result.dataOrNull!;
      expect(doc.pageCount, equals(3));
      expect(doc.metadata.title, equals('Multi-Page Test'));
      expect(doc.metadata.author, equals('Antigravity Architect'));

      expect(doc.pages[0].geometry.isPortrait, isTrue);
      expect(doc.pages[1].geometry.isLandscape, isTrue);
      expect(doc.pages[1].geometry.rotation, equals(90));
      expect(doc.pages[2].geometry.rotation, equals(180));
    });

    test('Encrypted PDF returns PdfPasswordRequiredError', () {
      final bytes = SamplePdfFixtures.createEncryptedPdfStub();
      final parser = PdfParser(bytes);
      final result = parser.parse();

      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<PdfPasswordRequiredError>());
      expect(result.errorOrNull?.message, contains('password-protected'));
    });

    test('Corrupt bytes without %PDF- returns PdfCorruptedError', () {
      final bytes = SamplePdfFixtures.createCorruptBytes();
      final parser = PdfParser(bytes);
      final result = parser.parse();

      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<PdfCorruptedError>());
      expect(result.errorOrNull?.message, contains('missing %PDF-'));
    });

    test('Truncated file returns PdfCorruptedError', () {
      final bytes = utf8.encode('%PDF-1.4\nshort');
      final parser = PdfParser(bytes);
      final result = parser.parse();

      expect(result.isFailure, isTrue);
      expect(result.errorOrNull, isA<PdfCorruptedError>());
    });
  });
}
