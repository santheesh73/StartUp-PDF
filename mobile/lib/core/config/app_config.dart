/// Application configuration flags and runtime environment attributes.
class AppConfig {
  final String appName;
  final String appVersion;
  final bool isOfflineModeForced;
  final int maxMemoryBufferBytes;

  const AppConfig({
    this.appName = 'Startup-PDF',
    this.appVersion = '0.1.0',
    this.isOfflineModeForced = true,
    this.maxMemoryBufferBytes =
        100 * 1024 * 1024, // 100 MB safe upper memory ceiling
  });

  static const AppConfig standard = AppConfig();
}
