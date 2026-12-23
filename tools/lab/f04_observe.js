'use strict';

const mode = '__MODE__';
const target = Process.getModuleByName('libtarget.so');
const address = target.getExportByName('calculate_value');

function bytes() {
  return Array.from(new Uint8Array(address.readByteArray(32)))
    .map(value => value.toString(16).padStart(2, '0')).join('');
}

send({event: 'before', mode, bytes: bytes()});
if (mode !== 'sample') {
  Interceptor.attach(address, {
    onEnter(args) { this.input = args[0].toInt32(); },
    onLeave(retval) {
      const original = retval.toInt32();
      if (mode === 'replace') retval.replace(777);
      send({event: 'call', input: this.input, original,
            delivered: mode === 'replace' ? 777 : original});
    }
  });
  Interceptor.flush();
}
send({event: 'ready', mode, bytes: bytes()});
