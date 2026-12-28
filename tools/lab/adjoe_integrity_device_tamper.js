'use strict';

// Laboratory only: alter one covered location, keep it altered, and restore on request.
// mode: function (F06 byte), segment (ELF header byte inside F07, outside F06), got (F08 slot).
const target = Process.getModuleByName('libadjoe_protection.so');
const mode = '__MODE__';
const vaddr = ptr('__VADDR__');
const address = target.base.add(vaddr);
const range = Process.findRangeByAddress(address);
if (range === null || !range.protection.includes('r')) {
  throw new Error('Selected address is not in a readable mapping');
}
const page = address.and(ptr(Process.pageSize - 1).not());
// Write-xor-execute: executable pages become rw- only while writing.
const writable = 'rw-';
let original;
let restoreValue;

function withWritablePage(action) {
  if (!Memory.protect(page, Process.pageSize, writable)) {
    throw new Error('Could not make the selected page writable');
  }
  try {
    action();
  } finally {
    if (!Memory.protect(page, Process.pageSize, range.protection)) {
      send({event: 'warning', message: 'Could not restore page protection ' + range.protection});
    }
  }
}

if (mode === 'got') {
  const libc = Process.getModuleByName('libc.so');
  original = address.readPointer();
  if (!original.equals(libc.getExportByName('__SYMBOL__'))) {
    throw new Error('GOT slot does not hold the expected libc symbol');
  }
  const replacement = libc.getExportByName('open');
  withWritablePage(() => address.writePointer(replacement));
  restoreValue = () => address.writePointer(original);
  send({event: 'altered', mode, address: address.toString(), original: original.toString(),
        changed: replacement.toString(), protection: range.protection});
} else {
  // Code bytes are written by the host through /proc/<pid>/mem as root: SELinux execmod
  // denies making a modified file-backed page executable again after mprotect.
  original = address.readU8();
  restoreValue = () => {};
  send({event: 'located', mode, address: address.toString(), original, protection: range.protection});
}

let altered = true;
rpc.exports = {
  probe() {
    return {value: address.readU8(), protection: Process.findRangeByAddress(address).protection};
  },
  restore() {
    if (!altered) return 'already-restored';
    withWritablePage(restoreValue);
    altered = false;
    const value = mode === 'got' ? address.readPointer().toString() : address.readU8();
    const after = Process.findRangeByAddress(address).protection;
    send({event: 'restored', mode, address: address.toString(), value, protection: after});
    return 'restored';
  }
};
