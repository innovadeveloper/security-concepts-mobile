'use strict';

const target = Process.getModuleByName('libadjoe_protection.so');
const mode = '__MODE__';
const address = target.base.add(__VADDR__);
const original = address.readU8();
const changed = original ^ 1;
const range = Process.findRangeByAddress(address);
if (range === null || !range.protection.includes('r')) {
  throw new Error('Selected reference byte is not in a readable mapping');
}
const page = address.sub(address.toUInt32() % Process.pageSize);
const writableProtection = range.protection.includes('x') ? 'rwx' : 'rw-';
let altered = false;

function restore() {
  if (!altered) return 'already-restored';
  if (!Memory.protect(page, Process.pageSize, writableProtection)) {
    throw new Error('Could not make the selected page writable for restoration');
  }
  try {
    address.writeU8(original);
  } finally {
    if (!Memory.protect(page, Process.pageSize, range.protection)) {
      throw new Error('Could not restore the original page protection');
    }
  }
  altered = false;
  send({event: 'restored', mode, address: address.toString(),
        value: address.readU8(), protection: range.protection});
  return 'restored';
}

if (!Memory.protect(page, Process.pageSize, writableProtection)) {
  throw new Error('Could not make the selected page writable');
}
try {
  address.writeU8(changed);
  altered = true;
} finally {
  if (!Memory.protect(page, Process.pageSize, range.protection)) {
    send({event: 'warning', message: 'Could not immediately restore page protection'});
  }
}
send({event: 'altered', mode, address: address.toString(), original, changed,
      protection: range.protection});
rpc.exports = {restore};
