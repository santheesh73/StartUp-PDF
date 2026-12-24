import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/app/app.dart';

void main() {
  testWidgets('App renders home screen with offline-first title', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const ProviderScope(child: StartupPdfApp()));

    await tester.pumpAndSettle();

    expect(find.text('Startup-PDF'), findsOneWidget);
    expect(find.text('Your files stay on your phone'), findsOneWidget);
    expect(find.text('PDF tools'), findsOneWidget);
  });
}
