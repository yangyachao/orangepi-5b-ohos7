export const CAST_BUNDLE_NAME = 'com.ohos.ohcast';
export const CAST_SERVICE_ABILITY = 'CastSourceServiceAbility';

// SceneBoard Control Center RPC codes (from hcastcomponent Constants)
export const CODE_CONTROL_CENTER_CLICK = 1002;
export const CODE_CONTROL_CENTER_PHONE_CLICK = 1006;

// Internal UI <-> CastSourceServiceAbility RPC codes
export const CMD_GET_STATE = 2001;
export const CMD_START_DISCOVERY = 2002;
export const CMD_STOP_DISCOVERY = 2003;
export const CMD_CONNECT_DEVICE = 2004;
export const CMD_DISCONNECT_DEVICE = 2005;

// SceneBoard CommonEvents (from hcastcomponent Constants)
export const EVENT_CAST_CONNECTED = 'ohcast.event.CAST_CONNECTED';
export const EVENT_CAST_DISCONNECTED = 'ohcast.event.CAST_DISCONNECTED';
export const EVENT_DISCONNECT_DEVICE = 'ohcast.event.DISCONNECT_DEVICE';
export const EVENT_GET_CONNECT_STATE = 'ohcast.event.CAST_GET_CONNECT_STATE';
export const EVENT_CLOSE_SUB_WINDOW = 'ohcast.event.CLOSE_SUB_WINDOW';
export const EVENT_OPEN_SUB_WINDOW = 'ohcast.event.OPEN_SUB_WINDOW';

// Internal service -> UI state update CommonEvent
export const EVENT_INTERNAL_STATE = 'ohcast.internal.STATE_CHANGED';

// Native WfdSource ConnectionState enum (wfd_def.h)
export const WFD_STATE_CONNECTED = 0;
export const WFD_STATE_DISCONNECTED = 1;
export const WFD_STATE_INIT = 2;
export const WFD_STATE_READY = 3;
export const WFD_STATE_PLAYING = 4;

export interface WfdDeviceItem {
  deviceId: string;
  deviceName: string;
  ipAddr: string;
  primaryDeviceType: string;
  secondaryDeviceType: string;
}

export interface WfdConnectionEvent {
  deviceId: string;
  deviceName: string;
  ipAddr: string;
  state: number;
  primaryDeviceType: string;
}

export interface WfdErrorEvent {
  code: number;
  message: string;
  mac: string;
}

export interface CastSnapshot {
  connectionState: string; // 'idle' | 'connecting' | 'connected' | 'playing'
  isDiscovering: boolean;
  connectedDeviceId: string;
  connectedDeviceName: string;
  connectedIp: string;
  connectingDeviceId: string;
  connectingDeviceName: string;
  devices: WfdDeviceItem[];
  lastError: string;
}

export interface NativeWfdSource {
  startDiscovery(): Promise<number>;
  stopDiscovery(): Promise<number>;
  addDevice(screenId: number, deviceId: string, deviceName?: string, primaryDeviceType?: string): Promise<number>;
  removeDevice(deviceId?: string): Promise<number>;
  on(event: string, callback: (data: Object) => void): void;
  off(event: string): void;
  release(): void;
}

interface NativeWfdModule {
  createSource(): NativeWfdSource;
}

export function createNativeWfdSource(): NativeWfdSource | null {
  try {
    const req = (globalThis as Record<string, Object>)['requireNapi'] as ((name: string) => Object) | undefined;
    if (!req) {
      return null;
    }
    const mod = req('multimedia.sharingwfd') as NativeWfdModule | undefined;
    if (!mod || typeof mod.createSource !== 'function') {
      return null;
    }
    return mod.createSource();
  } catch (e) {
    return null;
  }
}

export function createEmptySnapshot(): CastSnapshot {
  return {
    connectionState: 'idle',
    isDiscovering: false,
    connectedDeviceId: '',
    connectedDeviceName: '',
    connectedIp: '',
    connectingDeviceId: '',
    connectingDeviceName: '',
    devices: [],
    lastError: '',
  };
}
