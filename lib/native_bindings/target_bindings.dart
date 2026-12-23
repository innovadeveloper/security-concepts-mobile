import 'dart:ffi';

typedef _NativeFunction = Int32 Function(Int32);
typedef _DartFunction = int Function(int);

class TargetBindings {
  TargetBindings({DynamicLibrary? library}) {
    final target = library ?? DynamicLibrary.open('libtarget.so');
    calculateValue = target.lookupFunction<_NativeFunction, _DartFunction>(
      'calculate_value',
    );
    controlValue = target.lookupFunction<_NativeFunction, _DartFunction>(
      'control_value',
    );
  }

  late final int Function(int) calculateValue;
  late final int Function(int) controlValue;
}
