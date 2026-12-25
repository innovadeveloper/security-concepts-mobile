import '../features/lab/integrity_controller.dart';

import 'package:flutter/services.dart';

/// Estado observado por un verificador, no una garantía de seguridad global.
enum IntegrityStatus { match, mismatch, error }

/// Comparación de referencia con el archivo instalado, independiente de RAM.
enum InstalledIdentityStatus { matches, incompatible, indeterminate }

/// Resultado de una comprobación conjunta y puntual de las tres regiones.
class IntegritySnapshot {
  const IntegritySnapshot({
    required this.function,
    required this.segment,
    required this.references,
    required this.checkedAt,
    required this.elapsed,
  });

  final IntegrityStatus function;
  final IntegrityStatus segment;
  final IntegrityStatus references;
  final DateTime checkedAt;
  final Duration elapsed;

  bool get allMatch =>
      function == IntegrityStatus.match &&
      segment == IntegrityStatus.match &&
      references == IntegrityStatus.match;
}

/// Fachada experimental: requiere las bibliotecas y referencias del laboratorio.
class IntegrityService {
  static const _identityChannel = MethodChannel('runtime_integrity/identity');
  IntegrityService({IntegrityController? controller})
    : _controller = controller ?? IntegrityController(),
      _ownsController = controller == null;

  final IntegrityController _controller;
  final bool _ownsController;
  bool _disposed = false;

  /// Retorna null si la comprobación fue cancelada o no pudo ejecutarse.
  Future<IntegritySnapshot?> check() async {
    if (_disposed) throw StateError('IntegrityService ya fue liberado');
    final record = await _controller.check('integración');
    if (record == null || _disposed) return null;
    return IntegritySnapshot(
      function: _status(record.results[0]),
      segment: _status(record.results[1]),
      references: _status(record.results[2]),
      checkedAt: record.at,
      elapsed: record.elapsed,
    );
  }

  /// Requiere que libtarget.so ya esté cargada. No autentica el proceso.
  Future<InstalledIdentityStatus> checkInstalledIdentity() async {
    if (_disposed) throw StateError('IntegrityService ya fue liberado');
    try {
      final result = await _identityChannel.invokeMethod<String>('check');
      return switch (result) {
        'COINCIDE' => InstalledIdentityStatus.matches,
        'REFERENCIA_INCOMPATIBLE' => InstalledIdentityStatus.incompatible,
        _ => InstalledIdentityStatus.indeterminate,
      };
    } on PlatformException {
      return InstalledIdentityStatus.indeterminate;
    } on MissingPluginException {
      return InstalledIdentityStatus.indeterminate;
    }
  }

  void setForeground(bool foreground) {
    if (_disposed) throw StateError('IntegrityService ya fue liberado');
    _controller.setForeground(foreground);
  }

  void dispose() {
    if (_disposed) return;
    _disposed = true;
    if (_ownsController) _controller.dispose();
  }

  static IntegrityStatus _status(String value) => switch (value) {
    'MATCH' => IntegrityStatus.match,
    'MISMATCH' => IntegrityStatus.mismatch,
    _ => IntegrityStatus.error,
  };
}
