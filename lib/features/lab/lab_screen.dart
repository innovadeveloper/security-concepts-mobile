import 'package:flutter/material.dart';

import '../../native_bindings/target_bindings.dart';

class LabScreen extends StatefulWidget {
  const LabScreen({super.key});

  @override
  State<LabScreen> createState() => _LabScreenState();
}

class _LabScreenState extends State<LabScreen> {
  final _input = TextEditingController(text: '5');
  final _target = TargetBindings();
  String _result = '';

  @override
  void dispose() {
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
    body: Padding(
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
          ElevatedButton(onPressed: _calculate, child: const Text('Calcular')),
          const SizedBox(height: 16),
          Text(_result, key: const Key('result')),
        ],
      ),
    ),
  );
}
