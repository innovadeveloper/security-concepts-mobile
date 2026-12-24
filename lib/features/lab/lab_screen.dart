import 'package:flutter/material.dart';

import '../../native_bindings/target_bindings.dart';
import '../../native_bindings/integrity_bindings.dart';

class LabScreen extends StatefulWidget {
  const LabScreen({super.key});

  @override
  State<LabScreen> createState() => _LabScreenState();
}

class _LabScreenState extends State<LabScreen> {
  final _input = TextEditingController(text: '5');
  final _target = TargetBindings();
  final _integrity = IntegrityBindings();
  String _result = '';
  String _integrityResult = 'Sin verificar';
  String _segmentResult = 'Sin verificar';
  String _referenceResult = 'Sin verificar';

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  void _verifyIntegrity() {
    final watch = Stopwatch()..start();
    final result = _integrity.verify();
    watch.stop();
    setState(() {
      _integrityResult = '$result · ${watch.elapsedMicroseconds} µs';
    });
  }

  void _verifySegments() {
    final watch = Stopwatch()..start();
    final result = _integrity.verifySegments();
    watch.stop();
    setState(() {
      _segmentResult = '$result · ${watch.elapsedMicroseconds} µs';
    });
  }

  void _verifyReferences() {
    final watch = Stopwatch()..start();
    final result = _integrity.verifyReferences();
    watch.stop();
    setState(() {
      _referenceResult = '$result · ${watch.elapsedMicroseconds} µs';
    });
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
    body: SingleChildScrollView(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            TextField(
              key: const Key('input'),
              controller: _input,
              keyboardType: const TextInputType.numberWithOptions(signed: true),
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
              onPressed: _verifyIntegrity,
              child: const Text('Verificar integridad'),
            ),
            Text(_integrityResult, key: const Key('integrity-result')),
            SelectableText(_integrity.reference),
            const SizedBox(height: 24),
            ElevatedButton(
              onPressed: _verifySegments,
              child: const Text('Verificar segmentos'),
            ),
            Text(_segmentResult, key: const Key('segments-result')),
            const SizedBox(height: 24),
            ElevatedButton(
              onPressed: _verifyReferences,
              child: const Text('Verificar referencias'),
            ),
            Text(_referenceResult, key: const Key('references-result')),
          ],
        ),
      ),
    ),
  );
}
