import 'dart:async';
import 'dart:isolate';

import 'package:flutter/foundation.dart';

import '../../native_bindings/integrity_bindings.dart';

typedef IntegrityEvaluator = Future<List<String>> Function();

void _evaluateInWorker(SendPort reply) {
  try {
    final integrity = IntegrityBindings();
    reply.send([
      integrity.verify(),
      integrity.verifySegments(),
      integrity.verifyReferences(),
    ]);
  } catch (_) {
    reply.send(['ERROR', 'ERROR', 'ERROR']);
  }
}

class NativeIntegrityRunner {
  ReceivePort? _port;
  Isolate? _worker;

  Future<List<String>> evaluate() async {
    final port = ReceivePort();
    _port = port;
    try {
      final worker = await Isolate.spawn(_evaluateInWorker, port.sendPort);
      _worker = worker;
      final result = await port.first.timeout(const Duration(seconds: 10));
      if (result is List && result.every((item) => item is String)) {
        return result.cast<String>();
      }
      throw StateError('Comprobación cancelada');
    } finally {
      _worker?.kill(priority: Isolate.immediate);
      _worker = null;
      _port = null;
      port.close();
    }
  }

  void cancel() {
    _port?.sendPort.send(null);
    _worker?.kill(priority: Isolate.immediate);
  }
}

class IntegrityRecord {
  const IntegrityRecord({
    required this.reason,
    required this.at,
    required this.results,
    required this.elapsed,
  });

  final String reason;
  final DateTime at;
  final List<String> results;
  final Duration elapsed;
  bool get allMatch => results.every((result) => result == 'MATCH');
}

class IntegrityController extends ChangeNotifier {
  IntegrityController({IntegrityEvaluator? evaluator}) {
    _runner = evaluator == null ? NativeIntegrityRunner() : null;
    _evaluator = evaluator ?? _runner!.evaluate;
  }

  late final NativeIntegrityRunner? _runner;
  late final IntegrityEvaluator _evaluator;
  final List<IntegrityRecord> _history = [];
  List<IntegrityRecord> get history => List.unmodifiable(_history);
  IntegrityRecord? get latest => _history.isEmpty ? null : _history.first;
  Duration? get interval => _interval;
  bool get foreground => _foreground;
  String get operationResult => _operationResult;

  Future<void>? _ongoing;
  Timer? _timer;
  Duration? _interval;
  bool _foreground = true;
  bool _disposed = false;
  int _generation = 0;
  String _operationResult = 'Sin ejecutar';

  void setInterval(Duration? value) {
    if (_disposed) return;
    if (value != null && value <= Duration.zero) {
      throw ArgumentError.value(value, 'value', 'Debe ser positivo');
    }
    _interval = value;
    _resetTimer();
    notifyListeners();
  }

  void setForeground(bool value) {
    if (_disposed || _foreground == value) return;
    _foreground = value;
    _generation++;
    if (!value) _runner?.cancel();
    _resetTimer();
    notifyListeners();
    if (value) unawaited(check('reanudación'));
  }

  void _resetTimer() {
    _timer?.cancel();
    _timer = null;
    final current = _interval;
    if (_foreground && current != null && !_disposed) {
      _timer = Timer.periodic(current, (_) => unawaited(check('periódica')));
    }
  }

  Future<IntegrityRecord?> check(String reason) async {
    while (_ongoing != null) {
      if (reason == 'periódica') return null;
      await _ongoing;
      if (_disposed) return null;
    }
    if (_disposed || !_foreground) return null;
    final generation = _generation;
    final done = Completer<void>();
    _ongoing = done.future;
    final watch = Stopwatch()..start();
    try {
      List<String> results;
      try {
        results = await _evaluator();
        if (results.length != 3 ||
            results.any(
              (r) => !const {'MATCH', 'MISMATCH', 'ERROR'}.contains(r),
            )) {
          results = ['ERROR', 'ERROR', 'ERROR'];
        }
      } catch (_) {
        results = ['ERROR', 'ERROR', 'ERROR'];
      }
      watch.stop();
      if (_disposed || !_foreground || generation != _generation) return null;
      final record = IntegrityRecord(
        reason: reason,
        at: DateTime.now(),
        results: List.unmodifiable(results),
        elapsed: watch.elapsed,
      );
      _history.insert(0, record);
      if (_history.length > 100) _history.removeLast();
      debugPrint(
        'F09 ${record.at.toIso8601String()} ${record.reason} '
        '${record.results.join("/")} ${record.elapsed.inMicroseconds}us '
        'epoch_ms=${record.at.millisecondsSinceEpoch}',
      );
      notifyListeners();
      return record;
    } finally {
      _ongoing = null;
      done.complete();
    }
  }

  Future<void> performOperation() async {
    final record = await check('operación');
    if (_disposed) return;
    if (record == null || !_foreground) {
      _operationResult = 'Bloqueada: comprobación no disponible';
    } else if (!record.allMatch) {
      _operationResult = record.results.contains('MISMATCH')
          ? 'Bloqueada: alteración detectada'
          : 'Bloqueada: error de comprobación';
    } else {
      _operationResult = 'Operación local permitida';
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    _generation++;
    _timer?.cancel();
    _runner?.cancel();
    super.dispose();
  }
}
