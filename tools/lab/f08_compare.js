'use strict';
const mode = '__MODE__';
const target = Process.getModuleByName('libtarget.so');
const libc = Process.getModuleByName('libc.so');
const integrity = Process.getModuleByName('libintegrity.so');
const verifyFunction = new NativeFunction(integrity.getExportByName('integrity_verify_target'), 'int', []);
const verifySegments = new NativeFunction(integrity.getExportByName('integrity_verify_segments'), 'int', []);
const verifyReferences = new NativeFunction(integrity.getExportByName('integrity_verify_references'), 'int', []);
const slots = [
  {name: '__cxa_finalize', offset: 0x49b0},
  {name: '__cxa_atexit', offset: 0x49b8},
  {name: '__register_atfork', offset: 0x49c0},
];
function statuses(event) {
  const result = {event, function_status: verifyFunction(), segment_status: verifySegments(),
    reference_status: verifyReferences()};
  send(result);
  return result;
}
const before = statuses('before');
if (before.function_status !== 0 || before.segment_status !== 0 || before.reference_status !== 0) {
  throw new Error('Expected matching baseline before touching any reference');
}
for (const item of slots) {
  item.address = target.base.add(item.offset);
  item.current = item.address.readPointer();
  item.expected = libc.getExportByName(item.name);
  if (!item.current.equals(item.expected)) throw new Error('Unexpected slot: ' + item.name);
  send({event: 'slot', symbol: item.name, slot: item.address.toString(),
    value: item.current.toString(), provider: Process.getModuleByAddress(item.current).name});
}
if (mode === 'alter') {
  const selected = slots[2];
  const range = Process.findRangeByAddress(selected.address);
  if (range === null || range.protection !== 'r--') throw new Error('Expected read-only RELRO page');
  const page = selected.address.sub(selected.address.toUInt32() % Process.pageSize);
  const replacement = target.getExportByName('control_value');
  let writable = false;
  try {
    if (!Memory.protect(page, Process.pageSize, 'rw-')) throw new Error('Cannot make page writable');
    writable = true;
    selected.address.writePointer(replacement);
    const altered = statuses('altered');
    if (altered.function_status !== 0 || altered.segment_status !== 0 || altered.reference_status !== 1) {
      throw new Error('Unexpected checks while reference is changed');
    }
  } finally {
    if (writable) {
      try {
        selected.address.writePointer(selected.current);
      } finally {
        if (!Memory.protect(page, Process.pageSize, range.protection)) throw new Error('Failed to restore page protection');
      }
    }
  }
  const restored = statuses('restored');
  const restoredRange = Process.findRangeByAddress(selected.address);
  if (!selected.address.readPointer().equals(selected.current) || restoredRange === null ||
      restoredRange.protection !== range.protection || restored.function_status !== 0 ||
      restored.segment_status !== 0 || restored.reference_status !== 0) throw new Error('Restoration failed');
  send({event: 'protection', before: range.protection, restored: restoredRange.protection});
}
send({event: 'done'});
