import 'dart:async';

import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('remote update rejects invalid policies and keeps the valid policy', (tester) async {
    final sdk = AdjoeProtections();
    await sdk.initialize();
    final first = await sdk.refreshRemotePolicy();
    expect(first['reasonCode'], 'OK', reason: 'Publish valid-v2.json first');
    expect((await sdk.verifyStoredPolicyAlias('PAYMENTS_API'))['reasonCode'], 'OK');

    Future<void> waitFor(String file, String expected) async {
      // ignore: avoid_print
      print('WAITING_FOR_SERVER_FILE: $file');
      final deadline = DateTime.now().add(const Duration(minutes: 4));
      var observed = '';
      while (DateTime.now().isBefore(deadline)) {
        await Future<void>.delayed(const Duration(seconds: 5));
        final result = await sdk.refreshRemotePolicy();
        observed = '${result['reasonCode']}';
        if (observed == expected) {
          final preserved = await sdk.verifyStoredPolicyAlias('PAYMENTS_API');
          expect(preserved['reasonCode'], 'OK', reason: 'Previously saved policy must remain usable');
          // ignore: avoid_print
          print('SCENARIO_PASSED: $file -> $observed, previous policy OK');
          return;
        }
      }
      fail('Timed out waiting for $file: last result $observed');
    }

    await waitFor('bad-signature.json', 'SIGNATURE_INVALID');
    await waitFor('older-v1.json', 'VERSION_ROLLBACK_OR_CONFLICT');
    await waitFor('expired-v3.json', 'POLICY_INVALID');
    await sdk.close();
  }, timeout: const Timeout(Duration(minutes: 15)));
}
