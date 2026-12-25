import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/services/api/api_models.dart';

void main() {
  group('OnlineProcessingApi DTO Tests', () {
    test('JobRequestDto serializes correctly with idempotency key and correlation ID', () {
      const dto = JobRequestDto(
        toolId: 'word-to-pdf',
        parameters: {'quality': 'high'},
        files: [
          JobFileDto(
            fileId: '123e4567-e89b-12d3-a456-426614174000',
            filename: 'document.docx',
            sizeBytes: 10240,
            contentType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
          ),
        ],
        idempotencyKey: 'idem-key-test-123',
        correlationId: 'corr-id-test-456',
      );

      final json = dto.toJson();
      expect(json['toolId'], equals('word-to-pdf'));
      expect(json['idempotencyKey'], equals('idem-key-test-123'));
      expect(json['correlationId'], equals('corr-id-test-456'));
      expect((json['files'] as List).length, equals(1));
    });

    test(
      'JobResponseDto deserializes succeeded response with result artifact',
      () {
        final json = {
          'jobId': '123e4567-e89b-12d3-a456-426614174000',
          'toolId': 'word-to-pdf',
          'status': 'succeeded',
          'progressPercent': 100,
          'createdAt': '2026-10-18T12:00:00Z',
          'completedAt': '2026-10-18T12:00:05Z',
          'result': {
            'outputFileId': '223e4567-e89b-12d3-a456-426614174002',
            'filename': 'document.pdf',
            'sizeBytes': 24000,
            'downloadUrl':
                '/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result',
            'mimeType': 'application/pdf',
          },
        };

        final dto = JobResponseDto.fromJson(json);
        expect(dto.jobId, equals('123e4567-e89b-12d3-a456-426614174000'));
        expect(dto.isSucceeded, isTrue);
        expect(dto.isTerminal, isTrue);
        expect(dto.result?.filename, equals('document.pdf'));
        expect(
          dto.result?.downloadUrl,
          equals('/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result'),
        );
      },
    );

    test('JobResponseDto deserializes error with retryable flag and correlation ID', () {
      final json = {
        'jobId': '123e4567-e89b-12d3-a456-426614174000',
        'toolId': 'word-to-pdf',
        'status': 'failed',
        'progressPercent': 50,
        'createdAt': '2026-10-18T12:00:00Z',
        'error': {
          'code': 'CONVERSION_TIMEOUT',
          'message': 'Document conversion exceeded allocated time slice',
          'details': {'timeoutSeconds': 30},
          'retryable': true,
          'correlationId': 'req-timeout-789',
        },
      };

      final dto = JobResponseDto.fromJson(json);
      expect(dto.isFailed, isTrue);
      expect(dto.error?.code, equals('CONVERSION_TIMEOUT'));
      expect(dto.error?.retryable, isTrue);
      expect(dto.error?.correlationId, equals('req-timeout-789'));
    });

    test('ApiException formatting', () {
      const ex = ApiException(
        code: 'PAYLOAD_TOO_LARGE',
        message: 'File size exceeds maximum permitted limit',
        statusCode: 413,
      );

      expect(ex.toString(), contains('PAYLOAD_TOO_LARGE'));
      expect(ex.toString(), contains('413'));
    });
  });
}
