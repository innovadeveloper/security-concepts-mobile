import 'dart:ffi';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

typedef _CompareNative = Int32 Function(
  Pointer<Uint8>,
  UintPtr,
  Pointer<Uint8>,
  UintPtr,
);
typedef _CompareDart = int Function(Pointer<Uint8>, int, Pointer<Uint8>, int);
typedef _FileNative = Int32 Function(Pointer<Uint8>, Pointer<Uint8>, UintPtr);
typedef _FileDart = int Function(Pointer<Uint8>, Pointer<Uint8>, int);

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  testWidgets('SHA-256 comparison distinguishes match, mismatch and error', (
    tester,
  ) async {
    final libc = DynamicLibrary.open('libc.so');
    final malloc = libc
        .lookupFunction<
          Pointer<Uint8> Function(UintPtr),
          Pointer<Uint8> Function(int)
        >('malloc');
    final free = libc
        .lookupFunction<
          Void Function(Pointer<Uint8>),
          void Function(Pointer<Uint8>)
        >('free');
    final integrity = DynamicLibrary.open('libintegrity.so');
    final referenceDigest = integrity.lookupFunction<
      Pointer<Uint8> Function(),
      Pointer<Uint8> Function()
    >('integrity_reference_elf_sha256');
    final digestPointer = referenceDigest();
    expect(digestPointer, isNot(nullptr));
    expect(
      ascii.decode(digestPointer.asTypedList(64)),
      'ede778dd158a0fd49ad8590998864a4d96b30bc18f680a8bfbb9633f34073755',
    );
    expect(digestPointer[64], 0);
    final verifyReferences = integrity
        .lookupFunction<Int32 Function(), int Function()>(
          'integrity_verify_references',
        );
    expect(verifyReferences(), 2); // Target library has not been loaded.
    final compare = integrity.lookupFunction<_CompareNative, _CompareDart>(
      'integrity_compare_sha256',
    );
    final compareFile = integrity.lookupFunction<_FileNative, _FileDart>(
      'integrity_compare_file_sha256',
    );
    final checkInvalidReads = integrity
        .lookupFunction<Int32 Function(), int Function()>(
          'integrity_test_invalid_segment_reads',
        );
    expect(checkInvalidReads(), 0);
    final data = malloc(3);
    final expected = malloc(32);
    final dir = await Directory.systemTemp.createTemp('integrity_f05_');
    final file = File('${dir.path}/input.bin');
    final pathBytes = utf8.encode(file.path);
    final path = malloc(pathBytes.length + 1);
    try {
      final abc = Uint8List.fromList([0x61, 0x62, 0x63]);
      final abcDigest = _hex(
        'ba7816bf8f01cfea414140de5dae2223'
        'b00361a396177a9cb410ff61f20015ad',
      );
      final emptyDigest = _hex(
        'e3b0c44298fc1c149afbf4c8996fb924'
        '27ae41e4649b934ca495991b7852b855',
      );
      data.asTypedList(3).setAll(0, abc);
      expected.asTypedList(32).setAll(0, abcDigest);
      expect(compare(data, 3, expected, 32), 0); // MATCH
      path.asTypedList(pathBytes.length + 1).setAll(0, [...pathBytes, 0]);
      expect(compareFile(path, expected, 32), 2); // File not found.
      await file.writeAsBytes(abc);
      expect(compareFile(path, expected, 32), 0);
      await file.writeAsBytes([0x60, 0x62, 0x63]);
      expect(compareFile(path, expected, 32), 1);
      data.asTypedList(3)[0] ^= 1;
      expect(compare(data, 3, expected, 32), 1); // MISMATCH
      expect(compare(nullptr, 3, expected, 32), 2); // ERROR
      expect(compare(data, 3, nullptr, 32), 2);
      expect(compare(data, 3, expected, 31), 2);
      expect(compare(data, 2147483648, expected, 32), 2);
      expected.asTypedList(32).setAll(0, emptyDigest);
      expect(compare(nullptr, 0, expected, 32), 0);
      final directoryBytes = utf8.encode(dir.path);
      path.asTypedList(directoryBytes.length + 1).setAll(0, [
        ...directoryBytes,
        0,
      ]);
      expect(compareFile(path, expected, 32), 2); // Directory is not a file.
    } finally {
      free(data);
      free(expected);
      free(path);
      await dir.delete(recursive: true);
    }
  });
}

Uint8List _hex(String value) => Uint8List.fromList([
  for (var i = 0; i < value.length; i += 2)
    int.parse(value.substring(i, i + 2), radix: 16),
]);
