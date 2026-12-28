import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('SDK lifecycle reports unavailable checks', (tester) async {
    final sdk = AdjoeProtections();
    await expectLater(sdk.collectSignals(), throwsA(isA<PlatformException>().having((e) => e.code, 'code', 'NOT_INITIALIZED')));
    expect((await sdk.initialize())['checksAvailable'], true);
    final checks = (await sdk.collectSignals())['checks'] as List;
    final identity = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'PACKAGE_IDENTITY') as Map);
    final root = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'ROOT_SU_PATH') as Map);
    // Diagnostic evidence only; the expected status depends on the device.
    // ignore: avoid_print
    print('ROOT_SU_PATH evidence: $root');
    expect(['CLEAR', 'DETECTED', 'UNAVAILABLE', 'ERROR'], contains(root['status']));
    expect((root['observation'] as Map)['pathsChecked'], 4);
    final build = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'ANDROID_DEBUG_BUILD') as Map);
    expect(['CLEAR', 'DETECTED', 'UNAVAILABLE'], contains(build['status']));
    // ignore: avoid_print
    print('ANDROID_DEBUG_BUILD evidence: $build');
    final tracer = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'TRACER_PID') as Map);
    expect(['CLEAR', 'DETECTED', 'ERROR', 'UNAVAILABLE'], contains(tracer['status']));
    // ignore: avoid_print
    print('TRACER_PID evidence: $tracer');
    final modules = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'FRIDA_MODULE_MARKERS') as Map);
    expect(['CLEAR', 'DETECTED', 'ERROR', 'UNAVAILABLE'], contains(modules['status']));
    // ignore: avoid_print
    print('FRIDA_MODULE_MARKERS evidence: $modules');
    final emulator = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == 'EMULATOR_BUILD_MARKERS') as Map);
    expect(['CLEAR', 'DETECTED', 'UNAVAILABLE'], contains(emulator['status']));
    // ignore: avoid_print
    print('EMULATOR_BUILD_MARKERS evidence: $emulator');
    for (final id in ['ACTIVE_NETWORK_VPN', 'ACTIVE_NETWORK_PROXY', 'DEFAULT_HTTP_PROXY']) {
      final signal = Map<String, dynamic>.from(checks.firstWhere((c) => c['checkId'] == id) as Map);
      expect(['CLEAR', 'DETECTED', 'ERROR', 'UNAVAILABLE'], contains(signal['status']));
      // ignore: avoid_print
      print('$id evidence: $signal');
    }
    expect(identity['checkId'], 'PACKAGE_IDENTITY');
    expect(identity['status'], 'UNAVAILABLE');
    final observation = Map<String, dynamic>.from(identity['observation'] as Map);
    expect(observation['packageName'], 'com.example.adjoe_protections_example');
    expect((observation['currentSignerSha256'] as List).single, matches(RegExp(r'^[0-9a-f]{64}$')));
    final signer = (observation['currentSignerSha256'] as List).single as String;
    await sdk.initialize(expectedPackage: observation['packageName'] as String, expectedSigners: [signer]);
    expect(((await sdk.collectSignals())['checks'] as List).firstWhere((c) => c['checkId'] == 'PACKAGE_IDENTITY')['status'], 'CLEAR');
    await sdk.initialize(expectedPackage: 'example.different', expectedSigners: [signer]);
    expect(((await sdk.collectSignals())['checks'] as List).firstWhere((c) => c['checkId'] == 'PACKAGE_IDENTITY')['status'], 'DETECTED');
    await expectLater(sdk.initialize(expectedPackage: 'example.different', expectedSigners: ['bad']),
        throwsA(isA<PlatformException>().having((e) => e.code, 'code', 'INVALID_ARGUMENT')));
    // Depends on whether the consumed AAR was built with integrity references.
    expect(['INTEGRITY_REFERENCE_NOT_CONFIGURED', 'ALL_REFERENCES_MATCH'],
        contains((await sdk.verifyIntegrity())['reasonCode']));
    await sdk.close();
    await sdk.close();
    await expectLater(sdk.verifyIntegrity(), throwsA(isA<PlatformException>().having((e) => e.code, 'code', 'CLOSED')));
  });
}
