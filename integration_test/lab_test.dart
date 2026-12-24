import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:runtime_integrity_lab/integrity/integrity_service.dart';
import 'package:runtime_integrity_lab/main.dart';
import 'package:runtime_integrity_lab/native_bindings/target_bindings.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('integrity service returns native debug results', (tester) async {
    TargetBindings(); // Load the target before asking the verifier.
    final service = IntegrityService();
    try {
      final snapshot = await tester.runAsync(service.check);
      expect(snapshot, isNotNull);
      expect(snapshot!.function, IntegrityStatus.match);
      expect(snapshot.segment, IntegrityStatus.match);
      expect(snapshot.references, IntegrityStatus.match);
    } finally {
      service.dispose();
    }
  });

  testWidgets('C++ bindings and screen return known values', (tester) async {
    final target = TargetBindings();
    expect(target.calculateValue(5), 20);
    expect(target.calculateValue(-5), 0);
    expect(target.calculateValue(1073741818), 2147483646);
    expect(target.calculateValue(-1073741829), -2147483648);
    expect(target.controlValue(5), 5);

    await tester.pumpWidget(const MainApp());
    await tester.tap(find.text('Verificar integridad'));
    await _waitForMatch(tester, const Key('integrity-result'));
    expect(
      tester.widget<Text>(find.byKey(const Key('integrity-result'))).data,
      startsWith('MATCH ·'),
    );
    await tester.ensureVisible(find.text('Verificar segmentos'));
    await tester.tap(find.text('Verificar segmentos'));
    await _waitForMatch(tester, const Key('segments-result'));
    final segmentResult = tester.widget<Text>(
      find.byKey(const Key('segments-result')),
    );
    expect(segmentResult.data, startsWith('MATCH ·'));
    await tester.ensureVisible(find.text('Verificar referencias'));
    await tester.tap(find.text('Verificar referencias'));
    await _waitForMatch(tester, const Key('references-result'));
    final referenceResult = tester.widget<Text>(
      find.byKey(const Key('references-result')),
    );
    expect(referenceResult.data, startsWith('MATCH ·'));
    await tester.ensureVisible(find.text('Calcular'));
    await tester.tap(find.text('Calcular'));
    await tester.pump();
    expect(find.text('Resultado: 20\nControl: 5'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('input')), '1073741819');
    FocusManager.instance.primaryFocus?.unfocus();
    await tester.runAsync(
      () => SystemChannels.textInput.invokeMethod<void>('TextInput.hide'),
    );
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Calcular'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Calcular'));
    await tester.pump();
    expect(find.textContaining('Ingresa un entero'), findsOneWidget);
  });
}

Future<void> _waitForMatch(WidgetTester tester, Key key) async {
  for (var i = 0; i < 40; i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 250)),
    );
    await tester.pump();
    final text = tester.widget<Text>(find.byKey(key)).data;
    if (text != null && text.startsWith('MATCH ·')) return;
  }
  fail('No se observó MATCH para $key');
}
