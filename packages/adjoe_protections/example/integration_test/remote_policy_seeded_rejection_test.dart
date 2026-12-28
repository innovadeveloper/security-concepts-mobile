import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const expected = String.fromEnvironment('LAB_EXPECT_REASON', defaultValue: 'SIGNATURE_INVALID');

  testWidgets('reject remote update and retain previously seeded signed policy', (tester) async {
    final sdk = AdjoeProtections();
    await sdk.initialize();
    final before = await sdk.verifyStoredPolicyAlias('PAYMENTS_API');
    // ignore: avoid_print
    print('SEEDED_POLICY_BEFORE: $before');
    expect(before['reasonCode'], 'OK');
    final remote = await sdk.refreshRemotePolicy();
    // ignore: avoid_print
    print('REMOTE_REJECTION: $remote');
    expect(remote['reasonCode'], expected);
    final after = await sdk.verifyStoredPolicyAlias('PAYMENTS_API');
    // ignore: avoid_print
    print('SEEDED_POLICY_AFTER: $after');
    expect(after['reasonCode'], 'OK');
    await sdk.close();
  });
}
