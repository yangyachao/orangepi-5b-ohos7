// Run with the OpenHarmony source root as cwd after scripts/setup.sh.
// Uses the checkout's TypeScript compiler and mocks platform callbacks only.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const ts = require(process.cwd() + '/prebuilts/build-tools/common/js-framework/node_modules/typescript')
const base = 'applications/standard/'
const bt = fs.readFileSync(base + 'settings/feature/bluetooth/src/main/ets/BluetoothAdapter.ets', 'utf8')
const ui = fs.readFileSync(base + 'systemui/features/airplanecomponent/src/main/ets/default/model/AirplaneService.ts', 'utf8')
const timers = new Map()
let next = 1
let supported
const connection = {}
const events = { Support: {} }
const log = { info() {}, error() {}, showError() {} }
const context = {
  connection, EventBus: { getInstance: () => ({ emit() {} }) }, DELAY_DISCOVERY_START_DISCOVERY_TIME: 2000,
  commonEventManager: events, CommonEvent: events, LogUtil: log, Log: log, TAG: '',
  BluetoothUtils: { getLogMAC() { return '' } },
  BluetoothAdapter: { getInstance: () => ({ getBondedDeviceOrSubDevice: () => ({ profileMap: supported }) }) },
  DISCOVERY_RETRY_COUNT: 5, DELAY_DISCOVERY_STATE_TIME: 200, AIRPLANE_SUBSCRIBE_INFO: {},
  setTimeout(callback) { timers.set(next, callback); return next++ },
  clearTimeout(id) { timers.delete(id) }
}

// Compile the actual methods without evaluating unrelated platform imports.
function compile(source) {
  const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2019 } }).outputText
  return Function(...Object.keys(context), js + ';return Subject')(...Object.values(context))
}
function method(name, owner) {
  const source = ts.createSourceFile('adapter.ts', bt, ts.ScriptTarget.Latest)
  const cls = source.statements.find(node => ts.isClassDeclaration(node) && node.name.text === owner)
  return cls.members.find(node => node.name && node.name.getText(source) === name).getText(source)
}
const Adapter = compile('class Subject {eventGeneration=0;profileManager={isStart:false};' +
  ['registerEvents', 'releaseEvents', 'stop', 'startDiscovery', 'scheduleScanCheck', 'closeScanTimer'].map(name => method(name, 'BluetoothAdapter')).join('\n') +
  method('connectToDeviceId', 'BluetoothProfileManager') + '}')
const Airplane = compile(ui.slice(ui.indexOf('class AirplaneService'), ui.indexOf('const sAirplaneService'))
  .replace('class AirplaneService', 'class Subject'))

function checkProfiles() {
  const adapter = new Adapter()
  let calls = []
  adapter.profiles = new Map([4, 6, 1].map(id => [id, {
    getDeviceState: () => 0,
    connect() { calls.push(id); return id === 1 }
  }]))
  for (const [ids, expected, ok] of [[[6], [6], false], [[1, 4], [4, 1], true], [[], [4, 6, 1], true]]) {
    supported = new Set(ids)
    calls = []
    assert.equal(adapter.connectToDeviceId('mock'), ok)
    assert.deepEqual(calls, expected)
  }
}

async function checkEvents(instance, start, stop) {
  let releases = 0
  let subscribes = 0
  events.unsubscribe = handle => { assert.ok(handle); releases++ }
  events.createSubscriber = async () => { throw Error('offline') }
  events.subscribeToEvent = async () => { subscribes++ }
  await instance[start]()
  assert.equal(timers.size, 1)
  events.createSubscriber = async () => ({})
  const retry = [...timers.values()][0]
  timers.clear()
  retry()
  await new Promise(setImmediate)
  await instance[start]()
  assert.equal(subscribes, 1)
  instance[stop]()
  assert.equal(releases, 1)

  // Stop during creation, then during subscription, before the promise resolves.
  let finish
  events.createSubscriber = () => new Promise(resolve => { finish = resolve })
  let pending = instance[start]()
  instance[stop]()
  finish({})
  await pending
  assert.equal(subscribes, 1)
  assert.equal(releases, 1)
  events.createSubscriber = async () => ({})
  events.subscribeToEvent = () => new Promise(resolve => { finish = resolve })
  pending = instance[start]()
  await new Promise(setImmediate)
  instance[stop]()
  finish()
  await pending
  assert.equal(releases, 2)

  events.subscribeToEvent = async () => { throw Error('subscribe failed') }
  await instance[start]()
  assert.equal(timers.size, 1)
  instance[stop]()
  assert.equal(timers.size, 0)
}

function checkScan() {
  const adapter = Object.assign(new Adapter(), {
    isStart: true, isBluetoothPageShow: true, isAutoDiscover: true, eventSubscriber: {},
    isBluetoothOn: () => true, syncLocalNameWithDeviceName() {}
  })
  let active = false
  let starts = 0
  connection.isBluetoothDiscovering = () => active
  connection.startBluetoothDiscovery = () => { starts++; active = true }
  const tick = () => {
    assert.equal(timers.size, 1)
    const check = [...timers.values()][0]
    timers.clear()
    check()
  }
  adapter.startDiscovery()
  adapter.startDiscovery()
  tick()
  assert.equal(starts, 1)
  active = false
  tick()
  assert.equal(starts, 2)
  active = false
  adapter.isBluetoothPageShow = false
  tick()
  assert.equal(starts, 2)
  assert.equal(timers.size, 0)
  adapter.isBluetoothPageShow = true
  adapter.startDiscovery()
  adapter.closeScanTimer()
  assert.equal(timers.size, 0)
}

async function main() {
  checkScan()
  checkProfiles()
  await checkEvents(new Adapter(), 'registerEvents', 'stop')
  await checkEvents(new Airplane(), 'startService', 'stopService')
  console.log('PASS: scan lifecycle, profile selection, retry, cancellation and late completion')
}
main().catch(error => { console.error(error); process.exitCode = 1 })
