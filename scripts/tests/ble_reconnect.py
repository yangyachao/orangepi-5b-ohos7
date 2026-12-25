"""Exercise the actual patched retry methods against deterministic radio stubs."""
import os
from pathlib import Path
import subprocess
import tempfile

patch = Path(__file__).resolve().parents[2] / 'patches/03_drivers_hal/foundation_communication_bluetooth_service.patch'
code = '\n'.join(line[1:] for line in patch.read_text().splitlines() if line.startswith('+'))


def method(signature):
    start = code.index(signature)
    return code[start:code.index('\n}', start) + 2]


fixture = r"""
#include <algorithm>
#include <cassert>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
constexpr int HID_HOST_DEVICE_TYPE_BLE=1, BT_SUCCESS=0, ADAPTER_BLE=1, PROFILE_NAME_GATT_CLIENT=1;
enum BTStateID { STATE_TURN_ON=1 };
struct Radio {
    bool ready = true;
    int result = 0, calls = 0;
    int GetState(int) { return ready; }
    Radio *GetProfileService(int) { return this; }
    int Connect(bool passive) { assert(passive); ++calls; return result; }
    static Radio *GetInstance() { static Radio r; return &r; }
};
using IAdapterManager = Radio;
using IProfileManager = Radio;
struct RawAddress {
    std::string addr;
    std::string GetAddress() const { return addr; }
};
struct HidHostStateMachine {
    HidHostStateMachine(std::string) {}
    void Init() {}
    int deviceType_ = HID_HOST_DEVICE_TYPE_BLE;
    Radio *hogp_ = Radio::GetInstance();
    bool isPassiveReconnecting_ = false, autoReconnect_ = false;
    bool StartBlePassiveReconnect();
};
struct HidHostService {
    std::recursive_mutex mutex_;
    std::map<std::string, std::unique_ptr<HidHostStateMachine>> stateMachines_;
    std::set<std::string> saved{"mouse"}, paired, suppressedBleDevices_;
    int maxConnectionsNum_=2, bleAutoReconnectRetry_=0, timers=0;
    bool isStarted_=true, isShuttingDown_=false;
    int GetConnectionsDeviceNum() { return int(stateMachines_.size()); }
    void ScheduleBleAutoReconnect(int delay) { assert(delay>=1000 && delay<=4000); ++timers; }
    bool IsBleDevicePaired(std::string a) { return paired.count(a); }
    auto LoadAutoReconnectBleDevices() { return saved; }
    void RemoveAutoReconnectBleDevice(std::string a) { saved.erase(a); }
    void Disconnect(RawAddress a) { stateMachines_.erase(a.addr); }
    void ForgetBleDevice(const RawAddress &);
    void RetryBleAutoReconnect();
    void ProcessAutoReconnectBleDevices();
};
"""
main = r"""
int main() {
    HidHostService s;
    auto &radio = *Radio::GetInstance();
    radio.ready = false;
    s.ProcessAutoReconnectBleDevices();
    radio.ready = true;
    s.ProcessAutoReconnectBleDevices();
    assert(s.saved.count("mouse") && s.timers == 2 && radio.calls == 0);
    s.paired.insert("mouse");
    radio.result = -1;
    s.ProcessAutoReconnectBleDevices();
    assert(s.stateMachines_.empty() && s.timers == 3 && radio.calls == 1);
    radio.result = 0;
    s.ProcessAutoReconnectBleDevices();
    s.ProcessAutoReconnectBleDevices();
    assert(s.stateMachines_.at("mouse")->isPassiveReconnecting_ && radio.calls == 2);
    s.ForgetBleDevice({"mouse"});
    s.ProcessAutoReconnectBleDevices();
    assert(s.saved.empty() && s.stateMachines_.empty() && radio.calls == 2);
    HidHostService t;
    t.paired.insert("mouse");
    radio.result = -1;
    for (int i=0; i<15; ++i) t.ProcessAutoReconnectBleDevices();
    assert(t.timers == 10 && t.stateMachines_.empty() && t.saved.count("mouse"));
    t.isShuttingDown_=true;
    int before = radio.calls;
    t.ProcessAutoReconnectBleDevices();
    assert(radio.calls == before);
}
"""
methods = [method(signature) for signature in (
    'bool HidHostStateMachine::StartBlePassiveReconnect()',
    'void HidHostService::ForgetBleDevice(',
    'void HidHostService::RetryBleAutoReconnect()',
    'void HidHostService::ProcessAutoReconnectBleDevices()')]
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / 'test'
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++17', '-x', 'c++', '-', '-o', exe],
                   text=True, input='\n'.join([fixture, *methods, main]), check=True)
    subprocess.run([exe], check=True)
print('BLE reconnect tests passed')
