import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:runtime_integrity_lab/features/lab/integrity_controller.dart';
import 'package:runtime_integrity_lab/integrity/integrity_service.dart';

void main() {
  test('returns typed statuses and only accepts three matches', () async {
    var values = ['MATCH', 'MATCH', 'MATCH'];
    final controller = IntegrityController(evaluator: () async => values);
    final service = IntegrityService(controller: controller);
    final matched = await service.check();
    expect(matched!.allMatch, isTrue);
    expect(matched.function, IntegrityStatus.match);
    values = ['MATCH', 'MISMATCH', 'ERROR'];
    final failed = await service.check();
    expect(failed!.allMatch, isFalse);
    expect(failed.segment, IntegrityStatus.mismatch);
    expect(failed.references, IntegrityStatus.error);
    service.dispose();
    expect(() => service.setForeground(true), throwsStateError);
    await expectLater(service.check(), throwsStateError);
    // An injected controller remains owned by its caller.
    expect(await controller.check('manual'), isNotNull);
    controller.dispose();
  });

  test('returns null when the app is not in the foreground', () async {
    final controller = IntegrityController(
      evaluator: () async => ['MATCH', 'MATCH', 'MATCH'],
    );
    final service = IntegrityService(controller: controller);
    service.setForeground(false);
    expect(await service.check(), isNull);
    service.dispose();
    controller.dispose();
  });

  test('discard an in-flight result after service disposal', () async {
    final pending = Completer<List<String>>();
    final controller = IntegrityController(evaluator: () => pending.future);
    final service = IntegrityService(controller: controller);
    final result = service.check();
    service.dispose();
    pending.complete(['MATCH', 'MATCH', 'MATCH']);
    expect(await result, isNull);
    controller.dispose();
  });
}
