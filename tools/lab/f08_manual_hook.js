'use strict';

const target = Process.getModuleByName('libtarget.so');
const libc = Process.getModuleByName('libc.so');
const symbol = '__register_atfork';
const slot = target.base.add(0x49c0);
const original = slot.readPointer();
const replacement = target.getExportByName('control_value');
const expected = libc.getExportByName(symbol);
const range = Process.findRangeByAddress(slot);
if (range === null || range.protection !== 'r--') {
  throw new Error('Expected the F08 GOT slot on a read-only RELRO page');
}
if (!original.equals(expected)) {
  throw new Error('GOT slot does not contain the expected libc symbol');
}

const page = range.base;
let altered = false;
function restore() {
  if (!altered) return 'already-restored';
  if (!Memory.protect(page, Process.pageSize, 'rw-')) {
    throw new Error('Could not make the GOT page writable for restoration');
  }
  try {
    slot.writePointer(original);
  } finally {
    if (!Memory.protect(page, Process.pageSize, range.protection)) {
      throw new Error('Could not restore RELRO page protection');
    }
  }
  altered = false;
  send({event: 'restored', symbol, slot: slot.toString(),
        value: slot.readPointer().toString(), protection: range.protection});
  return 'restored';
}

if (!Memory.protect(page, Process.pageSize, 'rw-')) {
  throw new Error('Could not make the GOT page writable');
}
try {
  slot.writePointer(replacement);
  altered = true;
} finally {
  if (!Memory.protect(page, Process.pageSize, range.protection)) {
    // Keep the pointer restoration path available even if protection restore fails.
    send({event: 'warning', message: 'Could not immediately restore RELRO protection'});
  }
}

send({event: 'altered', symbol, slot: slot.toString(),
      original: original.toString(), replacement: replacement.toString(),
      protection: range.protection});
rpc.exports = {restore};
