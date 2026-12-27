import 'package:flutter/services.dart';

/// Initial transport for the SDK. No security checks are implemented yet.
class AdjoeProtections {
  static const _channel = MethodChannel('io.adjoe.protections/sdk');

  Future<Map<String, Object?>> initialize() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('initialize') ?? {});

  Future<Map<String, Object?>> collectSignals() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('collectSignals') ?? {});

  Future<Map<String, Object?>> verifyIntegrity() async =>
      Map<String, Object?>.from(await _channel.invokeMapMethod<String, Object?>('verifyIntegrity') ?? {});

  Future<void> close() => _channel.invokeMethod<void>('close');
}
