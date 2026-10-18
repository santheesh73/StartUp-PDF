import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/core/errors/app_error.dart';
import 'package:startup_pdf_mobile/core/result/result.dart';

void main() {
  group('Result Type Tests', () {
    test('Success encapsulates data correctly', () {
      const Result<int, AppError> result = Success(42);

      expect(result.isSuccess, isTrue);
      expect(result.isFailure, isFalse);
      expect(result.dataOrNull, equals(42));
      expect(result.errorOrNull, isNull);

      final folded = result.fold(
        onSuccess: (val) => 'val: $val',
        onFailure: (err) => 'err: ${err.message}',
      );
      expect(folded, equals('val: 42'));
    });

    test('Failure encapsulates error correctly', () {
      const error = FileSystemError(message: 'File not found');
      const Result<int, AppError> result = Failure(error);

      expect(result.isSuccess, isFalse);
      expect(result.isFailure, isTrue);
      expect(result.dataOrNull, isNull);
      expect(result.errorOrNull, equals(error));

      final folded = result.fold(
        onSuccess: (val) => 'val: $val',
        onFailure: (err) => err.message,
      );
      expect(folded, equals('File not found'));
    });
  });
}
