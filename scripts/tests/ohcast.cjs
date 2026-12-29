// Run with Node and the same TypeScript compiler as the OHCast SDK.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require(process.env.TYPESCRIPT || path.join(process.env.HOME,
  'Library/OpenHarmony/Sdk/23/ets/build-tools/ets-loader/node_modules/typescript'));
const base = path.join(__dirname, '../../apps/ohcast/entry/src/main/ets');
const events = [], handlers = {};
let removed;
let uid = 31, scans = 0, removeResult = 1;
const source = {
  on: (name, callback) => { handlers[name] = callback; },
  startDiscovery: async () => { scans++; return 0; },
  addDevice: async () => 0,
  removeDevice: async id => { removed = id; return removeResult; },
};
const mocks = {
  '@ohos.rpc': { RemoteObject: class {}, IPCSkeleton: { getCallingUid: () => uid } },
  '@ohos.process': { uid: 30 },
  '@ohos.bundle.bundleManager': { getBundleNameByUidSync: id => id === 31 ? 'com.ohos.sceneboard' : 'other' },
  '@ohos.hilog': { info() {}, error() {}, warn() {} },
  '@ohos.commonEventManager': {
    createSubscriber() {},
    publish: (event, options) => { events.push(event); },
  },
};
globalThis.requireNapi = name => name === 'multimedia.sharingwfd' ? { createSource: () => source } : class {};
function load(filename) {
  const code = ts.transpileModule(fs.readFileSync(path.join(base, filename), 'utf8'),
    { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } });
  const exports = {};
  new Function('exports', 'require', code.outputText)(exports, name =>
    name.startsWith('@') ? { default: mocks[name] } : mocks[name]);
  return exports;
}
async function test() {
  const p = mocks['../common/CastProtocol'] = load('common/CastProtocol.ts');
  const service = new (load('serviceability/CastSourceServiceAbility.ts').default)();
  service.onCreate({});
  const stub = service.onConnect({});
  let result;
  const call = (code, data) => stub.onRemoteMessageRequest(code, { readString: () => data },
    { writeInt: v => { result = v; }, writeString: v => { result = JSON.parse(v); } }, {});
  const state = async () => { await call(p.CMD_GET_STATE); return result; };
  assert.equal(await call(p.CMD_CONNECT_DEVICE, '{}'), false);
  assert.equal(await call(p.CODE_CONTROL_CENTER_CLICK), true);
  uid = 32;
  assert.equal(await call(p.CODE_CONTROL_CENTER_CLICK), false);
  assert.equal(await call(p.CMD_GET_STATE), false);
  assert.equal(scans, 1);
  uid = 30;
  const dev = { deviceId: 'tv', deviceName: 'TV' };
  await call(p.CMD_CONNECT_DEVICE, JSON.stringify(dev));
  assert.equal(result, -1);
  handlers.deviceFound([dev, { deviceId: 'other' }]);
  handlers.deviceFound([dev]);
  assert.deepEqual((await state()).devices.map(d => d.deviceId), ['tv']);
  handlers.deviceFound([]);
  assert.equal((await state()).devices.length, 0);
  handlers.deviceFound([dev]);
  await call(p.CMD_CONNECT_DEVICE, JSON.stringify(dev));
  assert.equal((await state()).connectionState, 'connecting');
  handlers.connectionStateChange({ ...dev, state: p.WFD_STATE_CONNECTED });
  assert.equal(events.includes(p.EVENT_CAST_CONNECTED), false);
  handlers.connectionStateChange({ ...dev, state: p.WFD_STATE_PLAYING });
  assert.equal(events.includes(p.EVENT_CAST_CONNECTED), true);
  await call(p.CMD_DISCONNECT_DEVICE, 'tv');
  assert.equal((await state()).connectionState, 'playing');
  assert.match(result.lastError, /未确认/);
  removeResult = 0;
  await call(p.CMD_DISCONNECT_DEVICE, 'tv');
  assert.equal((await state()).connectionState, 'idle');
  handlers.connectionStateChange({ ...dev, state: p.WFD_STATE_PLAYING });
  assert.equal((await state()).connectionState, 'idle');
  await call(p.CMD_START_DISCOVERY);
  handlers.deviceFound([dev]);
  await call(p.CMD_CONNECT_DEVICE, JSON.stringify(dev));
  handlers.error({ mac: 'tv', message: 'group formation failed', code: 18800006 });
  assert.match((await state()).lastError, /建组失败/);
  handlers.deviceFound([dev]);
  assert.equal((await state()).devices.length, 0);
  await call(p.CMD_START_DISCOVERY);
  handlers.deviceFound([dev]);
  await call(p.CMD_CONNECT_DEVICE, JSON.stringify(dev));
  handlers.error({ mac: 'tv', message: 'timeout', code: -1 });
  assert.equal((await state()).connectionState, 'idle');
  await call(p.CMD_START_DISCOVERY);
  handlers.deviceFound([dev]);
  await call(p.CMD_CONNECT_DEVICE, JSON.stringify(dev));
  removeResult = -1;
  await call(p.CMD_DISCONNECT_DEVICE, '');
  assert.equal(removed, 'tv');
  assert.equal((await state()).connectionState, 'connecting');
  removeResult = 0;
  await call(p.CMD_DISCONNECT_DEVICE, 'tv');
  handlers.connectionStateChange({ ...dev, state: p.WFD_STATE_CONNECTED });
  assert.equal((await state()).connectionState, 'idle');
  console.log('OHCast IPC and connection state checks passed');
}
test().catch(e => { console.error(e); process.exitCode = 1; });
