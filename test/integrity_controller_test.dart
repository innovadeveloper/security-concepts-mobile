import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:runtime_integrity_lab/features/lab/integrity_controller.dart';

void main() {
  test('operation is allowed only for fresh MATCH results', () async {
    var results = ['MATCH', 'MATCH', 'MATCH'];
    final controller = IntegrityController(evaluator: () async => results);
    await controller.performOperation();
    expect(controller.operationResult, 'Operación local permitida');
    results = ['MATCH', 'MISMATCH', 'MATCH'];
    await controller.performOperation();
    expect(controller.operationResult, 'Bloqueada: alteración detectada');
    results = ['MATCH', 'ERROR', 'MATCH'];
    await controller.performOperation();
    expect(controller.operationResult, 'Bloqueada: error de comprobación');
    expect(controller.history.length, 3);
    controller.dispose();
  });

  test(
    'checks serialize, skip periodic overlap and discard paused result',
    () async {
      final pending = Completer<List<String>>();
      var calls = 0;
      final controller = IntegrityController(
        evaluator: () {
          calls++;
          return pending.future;
        },
      );
      final first = controller.check('manual');
      expect(await controller.check('periódica'), isNull);
      expect(calls, 1);
      controller.setForeground(false);
      pending.complete(['MATCH', 'MATCH', 'MATCH']);
      expect(await first, isNull);
      expect(controller.history, isEmpty);
      await controller.performOperation();
      expect(
        controller.operationResult,
        'Bloqueada: comprobación no disponible',
      );
      controller.dispose();
    },
  );

  test('exceptions and malformed responses become ERROR', () async {
    final controller = IntegrityController(
      evaluator: () async => throw StateError('fallo'),
    );
    final record = await controller.check('manual');
    expect(record!.results, ['ERROR', 'ERROR', 'ERROR']);
    controller.dispose();
    final malformed = IntegrityController(evaluator: () async => ['MATCH']);
    expect((await malformed.check('manual'))!.results, [
      'ERROR',
      'ERROR',
      'ERROR',
    ]);
    malformed.dispose();
  });

  test('queued manual requests never evaluate concurrently', () async {
    final first = Completer<List<String>>();
    var calls = 0;
    final controller = IntegrityController(
      evaluator: () {
        calls++;
        return calls == 1
            ? first.future
            : Future.value(['MATCH', 'MATCH', 'MATCH']);
      },
    );
    final one = controller.check('manual');
    final two = controller.check('manual');
    expect(calls, 1);
    first.complete(['MATCH', 'MATCH', 'MATCH']);
    await Future.wait([one, two]);
    expect(calls, 2);
    expect(controller.history.length, 2);
    controller.dispose();
  });

  testWidgets('periodic checks stop while paused and resume on foreground', (
    tester,
  ) async {
    var calls = 0;
    final controller = IntegrityController(
      evaluator: () async {
        calls++;
        return ['MATCH', 'MATCH', 'MATCH'];
      },
    );
    controller.setInterval(const Duration(seconds: 1));
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();
    expect(calls, 1);
    controller.setForeground(false);
    await tester.pump(const Duration(seconds: 3));
    expect(calls, 1);
    controller.setForeground(true);
    await tester.pump();
    expect(calls, 2);
    expect(controller.latest!.reason, 'reanudación');
    controller.dispose();
    await tester.pump(const Duration(seconds: 2));
    expect(calls, 2);
  });
}
