import 'package:flutter/services.dart';

/// Transport for the experimental Android security SDK.
class AdjoeProtections {
  static const _channel = MethodChannel('io.adjoe.protections/sdk');

  Future<Map<String, Object?>> initialize({String? expectedPackage, List<String>? expectedSigners}) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('initialize', {
        'expectedPackage': expectedPackage,
        'expectedSigners': expectedSigners,
      }) ?? {});

  Future<Map<String, Object?>> collectSignals() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('collectSignals') ?? {});

  Future<Map<String, Object?>> verifyIntegrity() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyIntegrity') ?? {});

  Future<Map<String, Object?>> refreshRemotePolicy() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('refreshRemotePolicy') ?? {});

  Future<Map<String, Object?>> verifyStoredPolicyAlias(String alias) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyStoredPolicyAlias', {'alias': alias}) ?? {});

  /// Returns in-memory status and UTC times for the latest pinning attempt for an alias or host.
  Future<Map<String, Object?>> getLastPinningCheck(String aliasOrHost) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>(
        'getLastPinningCheck', {'key': aliasOrHost},
      ) ?? {});

  /// Refreshes the signed native policy and closes the Android task unless live TLS pinning succeeds.
  Future<Map<String, Object?>> enforceStartupPinning({required String alias}) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>(
        'enforceStartupPinning', {'alias': alias},
      ) ?? {});

  /// Executes a native TLS handshake with private CA, hostname and leaf SPKI pins.
  Future<Map<String, Object?>> verifyNativeTls({required String host, int port = 443, required String caPem, required List<String> pins, String? connectIp}) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyNativeTls', {
        'host': host, 'port': port, 'caPem': caPem, 'pins': pins, 'connectIp': connectIp,
      }) ?? {});

  /// Sets a per-domain in-memory policy; remote authenticity is not established.
  Future<Map<String, Object?>> configureNativeTls({required String host, int port = 443, required String caPem, required List<String> pins, String? connectIp}) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('configureNativeTls', {
        'host': host, 'port': port, 'caPem': caPem, 'pins': pins, 'connectIp': connectIp,
      }) ?? {});

  Future<Map<String, Object?>> verifyConfiguredNativeTls(String host) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyConfiguredNativeTls', {'host': host}) ?? {});

  /// Uses CA certificates compiled for this domain inside the native library.
  Future<Map<String, Object?>> verifyEmbeddedNativeTls({required String host, int port = 443, required List<String> pins, String? connectIp}) async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyEmbeddedNativeTls', {
        'host': host, 'port': port, 'pins': pins, 'connectIp': connectIp,
      }) ?? {});

  Future<void> close() => _channel.invokeMethod<void>('close');
}
