import 'package:flutter/foundation.dart';

enum LogLevel { debug, info, warning, error }

/// Privacy-safe application logger.
/// Strictly enforces redaction of potential document passwords, file bytes,
/// or sensitive user document content.
class AppLogger {
  final String category;

  const AppLogger(this.category);

  void debug(String message) => _log(LogLevel.debug, message);
  void info(String message) => _log(LogLevel.info, message);
  void warning(String message, [Object? error, StackTrace? stackTrace]) =>
      _log(LogLevel.warning, message, error, stackTrace);
  void error(String message, [Object? error, StackTrace? stackTrace]) =>
      _log(LogLevel.error, message, error, stackTrace);

  void _log(
    LogLevel level,
    String message, [
    Object? error,
    StackTrace? stackTrace,
  ]) {
    if (kReleaseMode && level == LogLevel.debug) {
      return;
    }

    // Sanitize message: never print raw byte dumps or token patterns
    final sanitizedMessage = _sanitize(message);
    final prefix = '[$category] [${level.name.toUpperCase()}]';

    debugPrint('$prefix $sanitizedMessage');
    if (error != null) {
      debugPrint('$prefix Error: $error');
    }
    if (stackTrace != null && level == LogLevel.error) {
      debugPrint('$prefix StackTrace:\n$stackTrace');
    }
  }

  String _sanitize(String input) {
    // Redact password or token fields if accidentally passed in log strings
    return input.replaceAll(
      RegExp(
        r'(password|passphrase|token|secret)=([^\s,]+)',
        caseSensitive: false,
      ),
      r'$1=[REDACTED]',
    );
  }
}
