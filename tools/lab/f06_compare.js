'use strict';
const mode = '__MODE__';
const target = Process.getModuleByName('libtarget.so');
const integrity = Process.getModuleByName('libintegrity.so');
const address = target.getExportByName('calculate_value');
const calculate = new NativeFunction(address, 'int', ['int']);
const verify = new NativeFunction(integrity.getExportByName('integrity_verify_target'), 'int', []);
function bytes() {
  return Array.from(new Uint8Array(address.readByteArray(32)))
    .map(value => value.toString(16).padStart(2, '0')).join('');
}
send({event: 'before', mode, bytes: bytes(), integrity: verify()});
let listener = null;
if (mode !== 'sample') {
  listener = Interceptor.attach(address, {
    onLeave(retval) {
      const original = retval.toInt32();
      if (mode === 'replace') retval.replace(777);
      send({event: 'return', original, delivered: mode === 'replace' ? 777 : original});
    }
  });
  Interceptor.flush();
}
send({event: 'after', mode, bytes: bytes(), integrity: verify(), calculated: calculate(5)});
if (listener !== null) {
  listener.detach();
  Interceptor.flush();
  send({event: 'restored', mode, bytes: bytes(), integrity: verify()});
}
