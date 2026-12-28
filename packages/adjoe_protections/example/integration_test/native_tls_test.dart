import 'dart:convert';

import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const caBase64 = String.fromEnvironment('LAB_CA_BASE64');
  const host = String.fromEnvironment('LAB_TLS_HOST');
  const pin = String.fromEnvironment('LAB_TLS_PIN');
  const ip = String.fromEnvironment('LAB_TLS_IP');
  const otherCa = String.fromEnvironment('LAB_OTHER_CA_BASE64');

  testWidgets('native TLS accepts matching pin and rejects different pins', (tester) async {
    expect(caBase64, isNotEmpty, reason: 'Provide --dart-define-from-file with laboratory CA');
    expect(host, isNotEmpty);
    expect(pin, isNotEmpty);
    final caPem = utf8.decode(base64.decode(caBase64));
    const backup = 'sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=';
    const different = 'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=';
    final sdk = AdjoeProtections();
    await sdk.initialize();
    final good = await sdk.verifyNativeTls(host: host, caPem: caPem, pins: [pin, backup], connectIp: ip.isEmpty ? null : ip);
    // ignore: avoid_print
    print('native TLS valid: $good');
    expect(good['status'], 'MATCH');
    final wrong = await sdk.verifyNativeTls(host: host, caPem: caPem, pins: [backup, different], connectIp: ip.isEmpty ? null : ip);
    // ignore: avoid_print
    print('native TLS wrong pins: $wrong');
    expect(wrong['status'], 'MISMATCH');
    if (ip.isNotEmpty) {
      final wrongHost = await sdk.verifyNativeTls(host: 'wrong.example', caPem: caPem, pins: [pin, backup], connectIp: ip);
      // ignore: avoid_print
      print('native TLS wrong hostname: $wrongHost');
      expect(wrongHost['reasonCode'], 'TLS_OR_CERTIFICATE_ERROR');
      if (otherCa.isNotEmpty) {
        final wrongCa = await sdk.verifyNativeTls(host: host, caPem: utf8.decode(base64.decode(otherCa)), pins: [pin, backup], connectIp: ip);
        // ignore: avoid_print
        print('native TLS wrong CA: $wrongCa');
        expect(wrongCa['reasonCode'], 'TLS_OR_CERTIFICATE_ERROR');
      }
    }
    final badCa = await sdk.verifyNativeTls(host: host, caPem: 'invalid CA', pins: [pin, backup]);
    expect(badCa['reasonCode'], 'INVALID_CONFIGURATION');
    final configured = await sdk.configureNativeTls(host: host, caPem: caPem, pins: [pin, backup], connectIp: ip.isEmpty ? null : ip);
    expect(configured['status'], 'CONFIGURED');
    final configuredResult = await sdk.verifyConfiguredNativeTls(host);
    expect(configuredResult['status'], 'MATCH');
    final embedded = await sdk.verifyEmbeddedNativeTls(host: host, pins: [pin, backup], connectIp: ip.isEmpty ? null : ip);
    // ignore: avoid_print
    print('native TLS embedded CAs: $embedded');
    expect(embedded['status'], 'MATCH');
    final embeddedWrongPin = await sdk.verifyEmbeddedNativeTls(host: host, pins: [backup, different], connectIp: ip.isEmpty ? null : ip);
    expect(embeddedWrongPin['status'], 'MISMATCH');
    final missingCa = await sdk.verifyEmbeddedNativeTls(host: 'unconfigured.example', pins: [pin, backup]);
    expect(missingCa['reasonCode'], 'EMBEDDED_CA_NOT_CONFIGURED');
    final unknown = await sdk.verifyConfiguredNativeTls('unknown.example');
    expect(unknown['reasonCode'], 'POLICY_NOT_CONFIGURED');
    await sdk.close();
  });
}
