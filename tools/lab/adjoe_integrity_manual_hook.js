'use strict';

const target = Process.getModuleByName('libadjoe_protection.so');
const libc = Process.getModuleByName('libc.so');
const symbol = '__SYMBOL__';
const replacementSymbol = '__REPLACEMENT__';
const slot = target.base.add(__SLOT_VADDR__);
const original = slot.readPointer();
const expected = libc.getExportByName(symbol);
const replacement = libc.getExportByName(replacementSymbol);
const range = Process.findRangeByAddress(slot);
const page = slot.sub(slot.toUInt32() % Process.pageSize);

if (range === null || range.protection !== 'r--') {
  throw new Error('Expected the selected GOT slot on a read-only RELRO page');
}
if (!original.equals(expected)) {
  throw new Error('Selected GOT slot does not contain the expected libc symbol');
}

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
    send({event: 'warning', message: 'Could not immediately restore RELRO protection'});
  }
}

send({event: 'altered', symbol, slot: slot.toString(), original: original.toString(),
      replacement: replacement.toString(), protection: range.protection});
rpc.exports = {restore};
