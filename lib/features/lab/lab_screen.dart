import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';

import '../../native_bindings/integrity_bindings.dart';
import '../../native_bindings/target_bindings.dart';
import 'integrity_controller.dart';

class LabScreen extends StatefulWidget {
  const LabScreen({super.key});

  @override
  State<LabScreen> createState() => _LabScreenState();
}

class _LabScreenState extends State<LabScreen> with WidgetsBindingObserver {
  final _input = TextEditingController(text: '5');
  final _target = TargetBindings();
  final _integrity = IntegrityBindings();
  final _controller = IntegrityController();
  Timer? _initialTimer;
  String _result = '';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      const configured = int.fromEnvironment('F09_START_DELAY_MS');
      final delay = kDebugMode ? configured.clamp(0, 30000) : 0;
      _initialTimer = Timer(Duration(milliseconds: delay), () {
        if (mounted) unawaited(_controller.check('inicio'));
      });
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _controller.setForeground(true);
    } else if (state == AppLifecycleState.hidden ||
        state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _controller.setForeground(false);
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _initialTimer?.cancel();
    _controller.dispose();
    _input.dispose();
    super.dispose();
  }

  void _calculate() {
    final value = int.tryParse(_input.text);
    setState(() {
      if (value == null || value < -1073741829 || value > 1073741818) {
        _result = 'Ingresa un entero entre -1073741829 y 1073741818.';
        return;
      }
      _result =
          'Resultado: ${_target.calculateValue(value)}\n'
          'Control: ${_target.controlValue(value)}';
    });
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Laboratorio nativo')),
    body: ListenableBuilder(
      listenable: _controller,
      builder: (context, _) {
        final latest = _controller.latest;
        String status(int index) => latest == null
            ? 'Sin verificar'
            : '${latest.results[index]} · conjunto ${latest.elapsed.inMicroseconds} µs';
        return SingleChildScrollView(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextField(
                  key: const Key('input'),
                  controller: _input,
                  keyboardType: const TextInputType.numberWithOptions(
                    signed: true,
                  ),
                  decoration: const InputDecoration(labelText: 'Número entero'),
                ),
                const SizedBox(height: 16),
                ElevatedButton(
                  onPressed: _calculate,
                  child: const Text('Calcular'),
                ),
                const SizedBox(height: 16),
                Text(_result, key: const Key('result')),
                const SizedBox(height: 24),
                ElevatedButton(
                  onPressed: () => unawaited(_controller.check('manual')),
                  child: const Text('Verificar integridad'),
                ),
                Text(status(0), key: const Key('integrity-result')),
                SelectableText(_integrity.reference),
                const SizedBox(height: 24),
                ElevatedButton(
                  onPressed: () => unawaited(_controller.check('manual')),
                  child: const Text('Verificar segmentos'),
                ),
                Text(status(1), key: const Key('segments-result')),
                const SizedBox(height: 24),
                ElevatedButton(
                  onPressed: () => unawaited(_controller.check('manual')),
                  child: const Text('Verificar referencias'),
                ),
                Text(status(2), key: const Key('references-result')),
                const SizedBox(height: 24),
                DropdownButton<int>(
                  key: const Key('interval'),
                  value: _controller.interval?.inSeconds ?? 0,
                  items: const [
                    DropdownMenuItem(
                      value: 0,
                      child: Text('Periódica desactivada'),
                    ),
                    DropdownMenuItem(value: 1, child: Text('Cada 1 segundo')),
                    DropdownMenuItem(value: 5, child: Text('Cada 5 segundos')),
                    DropdownMenuItem(
                      value: 15,
                      child: Text('Cada 15 segundos'),
                    ),
                  ],
                  onChanged: (seconds) {
                    if (seconds != null) {
                      _controller.setInterval(
                        seconds == 0 ? null : Duration(seconds: seconds),
                      );
                    }
                  },
                ),
                const SizedBox(height: 16),
                ElevatedButton(
                  onPressed: () => unawaited(_controller.performOperation()),
                  child: const Text('Ejecutar operación local'),
                ),
                Text(
                  _controller.operationResult,
                  key: const Key('operation-result'),
                ),
                const SizedBox(height: 24),
                Text('Historial (${_controller.history.length})'),
                for (final record in _controller.history.take(10))
                  Text(
                    '${record.at.toIso8601String()} · ${record.reason} · '
                    '${record.results.join(" / ")} · ${record.elapsed.inMicroseconds} µs',
                  ),
              ],
            ),
          ),
        );
      },
    ),
  );
}
