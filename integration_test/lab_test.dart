import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:runtime_integrity_lab/main.dart';
import 'package:runtime_integrity_lab/native_bindings/target_bindings.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('C++ bindings and screen return known values', (tester) async {
    final target = TargetBindings();
    expect(target.calculateValue(5), 20);
    expect(target.calculateValue(-5), 0);
    expect(target.calculateValue(1073741818), 2147483646);
    expect(target.calculateValue(-1073741829), -2147483648);
    expect(target.controlValue(5), 5);

    await tester.pumpWidget(const MainApp());
    await tester.tap(find.text('Verificar integridad'));
    await tester.pump();
    expect(
      find.byWidgetPredicate(
        (widget) =>
            widget is Text && (widget.data?.startsWith('MATCH ·') ?? false),
      ),
      findsOneWidget,
    );
    await tester.tap(find.text('Calcular'));
    await tester.pump();
    expect(find.text('Resultado: 20\nControl: 5'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('input')), '1073741819');
    await tester.tap(find.text('Calcular'));
    await tester.pump();
    expect(find.textContaining('Ingresa un entero'), findsOneWidget);
  });
}
