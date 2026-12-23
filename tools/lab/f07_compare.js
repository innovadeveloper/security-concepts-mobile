'use strict';
const mode = '__MODE__';
const target = Process.getModuleByName('libtarget.so');
const integrity = Process.getModuleByName('libintegrity.so');
const symbol = mode === 'control' ? 'control_value' : 'calculate_value';
const address = target.getExportByName(symbol);
const verifyFunction = new NativeFunction(integrity.getExportByName('integrity_verify_target'), 'int', []);
const verifySegments = new NativeFunction(integrity.getExportByName('integrity_verify_segments'), 'int', []);
const testInvalidReads = new NativeFunction(integrity.getExportByName('integrity_test_invalid_segment_reads'), 'int', []);
function bytes() {
  return Array.from(new Uint8Array(address.readByteArray(8)))
    .map(value => value.toString(16).padStart(2, '0')).join('');
}
function report(event) {
  const result = {event, mode, symbol, bytes: bytes(), function_status: verifyFunction(), segment_status: verifySegments()};
  send(result);
  return result;
}
const before = report('before');
if (before.function_status !== 0 || before.segment_status !== 0) throw new Error('Unexpected initial state');
if (mode === 'sample') {
  const invalidReadTest = testInvalidReads();
  if (invalidReadTest !== 0) throw new Error('Invalid read guard failed');
  const rounds = 100;
  for (let i = 0; i < 10; i++) {
    if (verifyFunction() !== 0 || verifySegments() !== 0) throw new Error('Warmup failed');
  }
  let start = Date.now();
  for (let i = 0; i < rounds; i++) if (verifyFunction() !== 0) throw new Error('Function check failed');
  const functionMs = Date.now() - start;
  start = Date.now();
  for (let i = 0; i < rounds; i++) if (verifySegments() !== 0) throw new Error('Segment check failed');
  const segmentMs = Date.now() - start;
  start = Date.now();
  for (let i = 0; i < rounds; i++) if (verifySegments() !== 0) throw new Error('Segment check failed');
  const segmentMsReverse = Date.now() - start;
  start = Date.now();
  for (let i = 0; i < rounds; i++) if (verifyFunction() !== 0) throw new Error('Function check failed');
  send({event: 'cost', rounds, function_ms: functionMs, segment_ms: segmentMs,
        segment_ms_reverse: segmentMsReverse, function_ms_reverse: Date.now() - start,
        invalid_read_test: invalidReadTest});
}
let listener = null;
if (mode !== 'sample') {
  listener = Interceptor.attach(address, { onEnter() {} });
  Interceptor.flush();
}
const during = report('during');
const functionExpected = mode === 'target' ? 1 : 0;
const segmentExpected = mode === 'sample' ? 0 : 1;
if (during.function_status !== functionExpected || during.segment_status !== segmentExpected) throw new Error('Unexpected instrumented state');
if (listener !== null) {
  listener.detach();
  Interceptor.flush();
}
const restored = report('restored');
if (restored.function_status !== 0 || restored.segment_status !== 0) throw new Error('Restoration failed');
send({event: 'done'});
