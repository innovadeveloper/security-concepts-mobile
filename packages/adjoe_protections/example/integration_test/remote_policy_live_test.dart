import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const expected = String.fromEnvironment('LAB_EXPECT_REASON', defaultValue: 'OK');

  testWidgets('signed remote policy is downloaded and used by alias', (tester) async {
    final sdk = AdjoeProtections();
    await sdk.initialize();
    final update = await sdk.refreshRemotePolicy();
    // ignore: avoid_print
    print('REMOTE_UPDATE: $update');
    expect(update['reasonCode'], expected);
    if (expected == 'OK') {
      final tls = await sdk.verifyStoredPolicyAlias('PAYMENTS_API');
      // ignore: avoid_print
      print('STORED_ALIAS: $tls');
      expect(tls['reasonCode'], 'OK');
      final repeat = await sdk.refreshRemotePolicy();
      // ignore: avoid_print
      print('SAME_VERSION_RETRY: $repeat');
      expect(repeat['reasonCode'], 'OK');
    }
    await sdk.close();
  });
}
