'use strict';
let listener = null;
const timer = setInterval(() => {
  const target = Process.findModuleByName('libtarget.so');
  if (target === null) return;
  try {
    const address = target.getExportByName('calculate_value');
    listener = Interceptor.attach(address, { onEnter() {} });
    Interceptor.flush();
    clearInterval(timer);
    send({event: 'hooked', epoch_ms: Date.now(), module: target.name});
  } catch (error) {
    clearInterval(timer);
    send({event: 'error', description: String(error)});
  }
}, 100);
send({event: 'ready', epoch_ms: Date.now()});
