import 'package:adjoe_protections/adjoe_protections.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

void main() => runApp(const MaterialApp(home: ExampleScreen()));

class ExampleScreen extends StatefulWidget {
  const ExampleScreen({super.key});

  @override
  State<ExampleScreen> createState() => _ExampleScreenState();
}

class _ExampleScreenState extends State<ExampleScreen> {
  final _sdk = AdjoeProtections();
  String _output = 'Sin ejecutar';
  String _gateStatus = 'CHECKING';
  String _gateAction = '';

  @override
  void initState() {
    super.initState();
    _checkStartupPinning();
  }

  Future<void> _checkStartupPinning() async {
    try {
      final result = await _sdk.enforceStartupPinning(alias: 'PAYMENTS_API');
      if (mounted) setState(() {
        _gateStatus = '${result['status']}';
        _gateAction = '${result['action']}';
        _output = '$result';
      });
    } on PlatformException catch (error) {
      if (mounted) setState(() {
        _gateStatus = 'BLOCKED';
        _output = 'Pinning falló: ${error.code}';
      });
    }
  }

  Future<void> _run(Future<Object?> Function() action) async {
    try {
      final result = await action();
      if (mounted) setState(() => _output = '$result');
    } on PlatformException catch (error) {
      if (mounted) setState(() => _output = 'Error: ${error.code}');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('SDK de seguridad: ejemplo')),
        body: Padding(
          padding: const EdgeInsets.all(24),
          child: _gateStatus == 'CHECKING'
              ? const Center(child: CircularProgressIndicator())
              : _gateAction == 'NOTIFY_APP'
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Text('Sin conexión o error de red: no se pudo verificar el canal seguro.'),
                          ElevatedButton(
                            onPressed: () {
                              setState(() => _gateStatus = 'CHECKING');
                              _checkStartupPinning();
                            },
                            child: const Text('Reintentar'),
                          ),
                          SelectableText(_output),
                        ],
                      ),
                    )
                  : _gateStatus != 'ALLOWED'
                  ? Center(child: Text('Acceso bloqueado por pinning.\n$_output'))
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Pinning nativo verificado; política remota firmada.'),
                        ElevatedButton(onPressed: () => _run(_sdk.refreshRemotePolicy), child: const Text('Actualizar política remota')),
                        ElevatedButton(onPressed: _checkStartupPinning, child: const Text('Volver a verificar y aplicar gate')),
                        ElevatedButton(onPressed: () => _run(() => _sdk.getLastPinningCheck('PAYMENTS_API')), child: const Text('Ver última verificación de pinning')),
                        ElevatedButton(onPressed: () => _run(_sdk.collectSignals), child: const Text('Recoger señales')),
                        ElevatedButton(onPressed: () => _run(_sdk.verifyIntegrity), child: const Text('Verificar integridad')),
                        SelectableText(_output),
                      ],
                    ),
        ),
      );
}
