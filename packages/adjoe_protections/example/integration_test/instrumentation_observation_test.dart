import 'dart:async';

import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

/// Laboratory observation: attach after READY, then detach after DURING.
void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  testWidgets('observe signals while an external agent may be attached', (tester) async {
    final sdk = AdjoeProtections();
    await sdk.initialize();
    Future<void> observe(String phase) async {
      final report = await sdk.collectSignals();
      final checks = report['checks'] as List;
      for (final id in ['TRACER_PID', 'FRIDA_MODULE_MARKERS']) {
        final check = checks.firstWhere((value) => value['checkId'] == id);
        // ignore: avoid_print
        print('LAB_$phase: $check');
        expect(['CLEAR', 'DETECTED', 'ERROR', 'UNAVAILABLE'], contains(check['status']));
      }
    }
    await observe('BEFORE');
    // ignore: avoid_print
    print('LAB_READY: waiting 20 seconds for a local observer');
    await Future<void>.delayed(const Duration(seconds: 20));
    await observe('DURING');
    // ignore: avoid_print
    print('LAB_DETACH: waiting 20 seconds for observer removal');
    await Future<void>.delayed(const Duration(seconds: 20));
    await observe('AFTER');
    await sdk.close();
  });
}
