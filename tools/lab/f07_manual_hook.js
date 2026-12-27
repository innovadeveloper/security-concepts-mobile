'use strict';

const mode = '__MODE__';
const symbol = mode === 'control' ? 'control_value' : 'calculate_value';
const target = Process.getModuleByName('libtarget.so');
const address = target.getExportByName(symbol);

send({event: 'hook-ready', mode, symbol, address: address.toString()});
const listener = Interceptor.attach(address, {
  onEnter(args) {
    this.input = args[0].toInt32();
  },
  onLeave(retval) {
    const original = retval.toInt32();
    const replacement = mode === 'control' ? 777 : 777;
    retval.replace(replacement);
    send({event: 'hook-call', mode, symbol, input: this.input,
          original, delivered: replacement});
  }
});
Interceptor.flush();

// Keep the Frida script and listener alive until the Python wrapper unloads it.
rpc.exports = {
  detach() {
    listener.detach();
    Interceptor.flush();
    return true;
  }
};
