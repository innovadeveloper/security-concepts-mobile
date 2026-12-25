import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:runtime_integrity_lab/features/lab/integrity_controller.dart';
import 'package:runtime_integrity_lab/integrity/integrity_service.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test(
    'identity channel keeps incompatible and unavailable results distinct',
    () async {
      const channel = MethodChannel('runtime_integrity/identity');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      var response = 'COINCIDE';
      messenger.setMockMethodCallHandler(channel, (call) async {
        expect(call.method, 'check');
        if (response == 'THROW') throw PlatformException(code: 'failed');
        return response;
      });
      final service = IntegrityService();
      try {
        expect(
          await service.checkInstalledIdentity(),
          InstalledIdentityStatus.matches,
        );
        response = 'REFERENCIA_INCOMPATIBLE';
        expect(
          await service.checkInstalledIdentity(),
          InstalledIdentityStatus.incompatible,
        );
        response = 'INDETERMINADO';
        expect(
          await service.checkInstalledIdentity(),
          InstalledIdentityStatus.indeterminate,
        );
        response = 'unexpected';
        expect(
          await service.checkInstalledIdentity(),
          InstalledIdentityStatus.indeterminate,
        );
        response = 'THROW';
        expect(
          await service.checkInstalledIdentity(),
          InstalledIdentityStatus.indeterminate,
        );
      } finally {
        service.dispose();
        messenger.setMockMethodCallHandler(channel, null);
      }
    },
  );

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
