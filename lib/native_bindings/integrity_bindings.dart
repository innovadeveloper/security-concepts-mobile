import 'dart:convert';
import 'dart:ffi';

class IntegrityBindings {
  IntegrityBindings() {
    final library = DynamicLibrary.open('libintegrity.so');
    _verify = library.lookupFunction<Int32 Function(), int Function()>(
      'integrity_verify_target',
    );
    _verifySegments = library.lookupFunction<Int32 Function(), int Function()>(
      'integrity_verify_segments',
    );
    _verifyReferences = library
        .lookupFunction<Int32 Function(), int Function()>(
          'integrity_verify_references',
        );
    _label = library
        .lookupFunction<Pointer<Uint8> Function(), Pointer<Uint8> Function()>(
          'integrity_reference_label',
        );
  }

  late final int Function() _verify;
  late final int Function() _verifySegments;
  late final int Function() _verifyReferences;
  late final Pointer<Uint8> Function() _label;

  String verify() => _status(_verify());
  String verifySegments() => _status(_verifySegments());
  String verifyReferences() => _status(_verifyReferences());

  String _status(int status) => switch (status) {
    0 => 'MATCH',
    1 => 'MISMATCH',
    _ => 'ERROR',
  };

  String get reference {
    final pointer = _label();
    if (pointer == nullptr) return 'Referencia no disponible';
    final bytes = <int>[];
    for (var i = 0; i < 128; i++) {
      final byte = pointer[i];
      if (byte == 0) return utf8.decode(bytes);
      bytes.add(byte);
    }
    return 'Referencia inválida';
  }
}
