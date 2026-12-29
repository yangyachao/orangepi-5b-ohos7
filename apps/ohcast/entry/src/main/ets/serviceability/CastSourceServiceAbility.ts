import bundleManager from '@ohos.bundle.bundleManager';
import process from '@ohos.process';
import rpc from '@ohos.rpc';
import commonEventManager from '@ohos.commonEventManager';
import hilog from '@ohos.hilog';
import {
  CAST_BUNDLE_NAME,
  CastSnapshot,
  CMD_CONNECT_DEVICE,
  CMD_DISCONNECT_DEVICE,
  CMD_GET_STATE,
  CMD_START_DISCOVERY,
  CMD_STOP_DISCOVERY,
  CODE_CONTROL_CENTER_CLICK,
  CODE_CONTROL_CENTER_PHONE_CLICK,
  createEmptySnapshot,
  createNativeWfdSource,
  EVENT_CAST_CONNECTED,
  EVENT_CAST_DISCONNECTED,
  EVENT_DISCONNECT_DEVICE,
  EVENT_GET_CONNECT_STATE,
  EVENT_INTERNAL_STATE,
  NativeWfdSource,
  WFD_STATE_CONNECTED,
  WFD_STATE_DISCONNECTED,
  WFD_STATE_PLAYING,
  WfdConnectionEvent,
  WfdDeviceItem,
  WfdErrorEvent,
} from '../common/CastProtocol';

const DOMAIN = 0xD004700;
const TAG = 'OHCastService';

const rawServiceExt: any = (globalThis as any).requireNapi('app.ability.ServiceExtensionAbility');
const ServiceExtensionAbilityBase: any =
  (rawServiceExt && rawServiceExt.default) ? rawServiceExt.default : rawServiceExt;

class CastSourceController {
  private source: NativeWfdSource | null = null;
  private snapshot: CastSnapshot = createEmptySnapshot();
  private deviceMap: Map<string, WfdDeviceItem> = new Map();
  private lastScanStart: number = 0;

  private clearPeers(): void {
    this.deviceMap.clear();
    this.snapshot.devices = [];
  }

  private subscriber: commonEventManager.CommonEventSubscriber | null = null;

  init(): void {
    this.ensureSource();
    this.subscribeSceneBoardEvents();
  }

  destroy(): void {
    if (this.subscriber) {
      try {
        commonEventManager.unsubscribe(this.subscriber, () => {});
      } catch (e) {
        hilog.warn(DOMAIN, TAG, 'unsubscribe failed: %{public}s', String(e));
      }
      this.subscriber = null;
    }
    if (this.source) {
      try {
        this.source.stopDiscovery();
        this.source.release();
      } catch (e) {
        hilog.warn(DOMAIN, TAG, 'release wfd source failed: %{public}s', String(e));
      }
      this.source = null;
    }
  }

  getSnapshotJson(): string {
    return JSON.stringify(this.snapshot);
  }

  private ensureSource(): NativeWfdSource | null {
    if (this.source) {
      return this.source;
    }
    const src = createNativeWfdSource();
    if (!src) {
      hilog.error(DOMAIN, TAG, 'Failed to load multimedia.sharingwfd native module');
      this.snapshot.lastError = '底层无线投屏模块加载失败';
      this.broadcastInternalState();
      return null;
    }
    this.source = src;
    this.source.on('deviceFound', (raw: Object) => {
      const list = raw as WfdDeviceItem[];
      if (!Array.isArray(list) || !this.snapshot.isDiscovering || this.snapshot.connectionState !== 'idle') {
        return;
      }
      hilog.info(DOMAIN, TAG, 'onDeviceFound count=%{public}d', list.length);
      // OnP2pPeersChanged supplies a full snapshot, not incremental additions.
      this.clearPeers();
      for (const dev of list) {
        if (!dev || !dev.deviceId) {
          continue;
        }
        this.deviceMap.set(dev.deviceId, {
          deviceId: dev.deviceId,
          deviceName: dev.deviceName || dev.deviceId,
          ipAddr: dev.ipAddr || '',
          primaryDeviceType: dev.primaryDeviceType || '',
          secondaryDeviceType: dev.secondaryDeviceType || '',
        });
      }
      this.snapshot.devices = Array.from(this.deviceMap.values());
      this.broadcastInternalState();
    });

    this.source.on('connectionStateChange', (raw: Object) => {
      const ev = raw as WfdConnectionEvent;
      const expected = this.snapshot.connectedDeviceId || this.snapshot.connectingDeviceId;
      if (!ev || !expected || (ev.deviceId && ev.deviceId !== expected)) {
        return;
      }
      hilog.info(DOMAIN, TAG, 'connectionStateChange state=%{public}d dev=%{public}s ip=%{public}s',
        ev.state, ev.deviceName || '', ev.ipAddr || '');
      if (ev.state === WFD_STATE_CONNECTED || ev.state === WFD_STATE_PLAYING) {
        this.snapshot.connectionState = (ev.state === WFD_STATE_PLAYING) ? 'playing' : 'connected';
        this.snapshot.isDiscovering = false;
        this.snapshot.connectedDeviceId = ev.deviceId || this.snapshot.connectingDeviceId;
        this.snapshot.connectedDeviceName =
          ev.deviceName || this.snapshot.connectingDeviceName || ev.deviceId || '无线显示器';
        this.snapshot.connectedIp = ev.ipAddr || '';
        this.snapshot.connectingDeviceId = '';
        this.snapshot.connectingDeviceName = '';
        this.snapshot.lastError = '';
        if (ev.state === WFD_STATE_PLAYING) {
          this.publishSceneBoardEvent(EVENT_CAST_CONNECTED);
        }
      } else if (ev.state === WFD_STATE_DISCONNECTED) {
        this.snapshot.connectionState = 'idle';
        this.snapshot.connectedDeviceId = '';
        this.snapshot.connectedDeviceName = '';
        this.snapshot.connectedIp = '';
        this.snapshot.connectingDeviceId = '';
        this.snapshot.connectingDeviceName = '';
        this.publishSceneBoardEvent(EVENT_CAST_DISCONNECTED);
      }
      this.broadcastInternalState();
    });

    this.source.on('error', (raw: Object) => {
      const ev = raw as WfdErrorEvent;
      hilog.error(DOMAIN, TAG, 'wfd error code=%{public}d msg=%{public}s', ev?.code ?? -1, ev?.message ?? '');
      if (ev?.mac && ev.mac !== this.snapshot.connectedDeviceId && ev.mac !== this.snapshot.connectingDeviceId) {
        return;
      }
      if (this.snapshot.connectedDeviceId) {
        this.disconnectDevice(this.snapshot.connectedDeviceId).then((ret) => {
          if (ret === 0) {
            this.snapshot.lastError = '投屏已中断，请重新连接';
            this.broadcastInternalState();
          }
        });
        return;
      }
      if (this.snapshot.connectionState === 'connecting') {
        this.clearPeers();
        this.snapshot.isDiscovering = false;
        this.snapshot.connectionState = 'idle';
        this.snapshot.connectingDeviceId = '';
        this.snapshot.connectingDeviceName = '';
      }
      if (ev?.message === 'group formation failed') {
        this.snapshot.lastError = '无线直连建组失败，请确认电视仍在等待投屏后刷新';
      } else if (ev?.message === 'peer unavailable') {
        this.snapshot.lastError = '接收器已不可用，请刷新后重试';
      } else if (ev?.code === 18800008) {
        this.snapshot.lastError = '等待接收器超时，请刷新后重试';
      } else {
        this.snapshot.lastError = ev ? `投屏连接异常 (${ev.code})` : '投屏连接失败';
      }
      this.broadcastInternalState();
    });

    return this.source;
  }

  async startDiscovery(): Promise<number> {
    const src = this.ensureSource();
    if (!src) {
      return -1;
    }
    if (this.snapshot.connectionState !== 'idle') {
      return -1;
    }
    // The tile and its UI extension can request the same scan on open.
    const now = Date.now();
    if (this.snapshot.isDiscovering && now >= this.lastScanStart && now - this.lastScanStart < 800) {
      return 0;
    }
    this.lastScanStart = now;
    this.snapshot.lastError = '';
    this.clearPeers();
    this.snapshot.isDiscovering = true;
    this.broadcastInternalState();
    const ret = await src.startDiscovery().catch(() => -1);
    hilog.info(DOMAIN, TAG, 'startDiscovery ret=%{public}d', ret);
    if (ret !== 0) {
      this.snapshot.isDiscovering = false;
      this.snapshot.lastError = `启动设备搜索失败 (${ret})`;
      this.broadcastInternalState();
    }
    return ret;
  }

  async stopDiscovery(): Promise<number> {
    if (!this.source) {
      return 0;
    }
    this.snapshot.isDiscovering = false;
    const ret = await this.source.stopDiscovery();
    hilog.info(DOMAIN, TAG, 'stopDiscovery ret=%{public}d', ret);
    this.broadcastInternalState();
    return ret;
  }

  async connectDevice(deviceId: string, deviceName: string, primaryDeviceType: string): Promise<number> {
    const src = this.ensureSource();
    const selected = this.deviceMap.get(deviceId);
    if (!src || !selected || this.snapshot.connectionState !== 'idle') {
      return -1;
    }
    this.snapshot.lastError = '';
    this.snapshot.isDiscovering = false;
    this.clearPeers();
    this.snapshot.connectionState = 'connecting';
    this.snapshot.connectingDeviceId = deviceId;
    this.snapshot.connectingDeviceName = selected.deviceName || deviceId;
    this.broadcastInternalState();
    hilog.info(DOMAIN, TAG, 'addDevice id=%{public}s name=%{public}s', deviceId, deviceName);
    const ret = await src.addDevice(0, deviceId, selected.deviceName, selected.primaryDeviceType).catch(() => -1);
    hilog.info(DOMAIN, TAG, 'addDevice ret=%{public}d', ret);
    if (ret !== 0 && this.snapshot.connectingDeviceId === deviceId) {
      this.snapshot.connectionState = 'idle';
      this.snapshot.connectingDeviceId = '';
      this.snapshot.connectingDeviceName = '';
      this.snapshot.lastError = ret === 18800006 ? '接收器已不可用，请刷新后重试' : `发起投屏连接失败 (${ret})`;
      this.broadcastInternalState();
    }
    return ret;
  }

  async disconnectDevice(deviceId: string): Promise<number> {
    if (!this.source) {
      this.snapshot.connectionState = 'idle';
      this.publishSceneBoardEvent(EVENT_CAST_DISCONNECTED);
      this.broadcastInternalState();
      return 0;
    }
    const targetId = deviceId || this.snapshot.connectedDeviceId || '';
    hilog.info(DOMAIN, TAG, 'removeDevice id=%{public}s', targetId);
    const ret = await this.source.removeDevice(targetId).catch(() => -1);
    if (ret !== 0 && this.snapshot.connectionState !== 'idle') {
      this.snapshot.lastError = '断开未确认，请重试并检查大屏';
      this.broadcastInternalState();
      return ret;
    }
    this.snapshot.connectionState = 'idle';
    this.snapshot.connectedDeviceId = '';
    this.snapshot.connectedDeviceName = '';
    this.snapshot.connectedIp = '';
    this.snapshot.connectingDeviceId = '';
    this.snapshot.connectingDeviceName = '';
    this.snapshot.lastError = '';
    this.publishSceneBoardEvent(EVENT_CAST_DISCONNECTED);
    this.broadcastInternalState();
    return ret;
  }

  private subscribeSceneBoardEvents(): void {
    const info: commonEventManager.CommonEventSubscribeInfo = {
      publisherBundleName: 'com.ohos.sceneboard',
      events: [EVENT_DISCONNECT_DEVICE, EVENT_GET_CONNECT_STATE],
    };
    commonEventManager.createSubscriber(info, (err, sub) => {
      if (err || !sub) {
        hilog.error(DOMAIN, TAG, 'createSubscriber failed: %{public}s', JSON.stringify(err));
        return;
      }
      this.subscriber = sub;
      commonEventManager.subscribe(sub, (subErr, data) => {
        if (subErr || !data) {
          return;
        }
        hilog.info(DOMAIN, TAG, 'Received SceneBoard event: %{public}s', data.event);
        if (data.event === EVENT_DISCONNECT_DEVICE) {
          this.disconnectDevice('');
        } else if (data.event === EVENT_GET_CONNECT_STATE) {
          const isConn =
            this.snapshot.connectionState === 'playing';
          this.publishSceneBoardEvent(isConn ? EVENT_CAST_CONNECTED : EVENT_CAST_DISCONNECTED);
        }
      });
    });
  }

  private publishSceneBoardEvent(eventName: string): void {
    commonEventManager.publish(eventName, (err) => {
      if (err) {
        hilog.error(DOMAIN, TAG, 'publish %{public}s failed: %{public}s', eventName, JSON.stringify(err));
      } else {
        hilog.info(DOMAIN, TAG, 'published %{public}s', eventName);
      }
    });
  }

  private broadcastInternalState(): void {
    const options: commonEventManager.CommonEventPublishData = {
      bundleName: CAST_BUNDLE_NAME,
      data: this.getSnapshotJson(),
    };
    commonEventManager.publish(EVENT_INTERNAL_STATE, options, (err) => {
      if (err) {
        hilog.warn(DOMAIN, TAG, 'publish internal state failed: %{public}s', JSON.stringify(err));
      }
    });
  }
}

class CastRpcStub extends rpc.RemoteObject {
  private controller: CastSourceController;

  constructor(controller: CastSourceController) {
    super('com.ohos.ohcast.CastSourceServiceAbility');
    this.controller = controller;
  }

  async onRemoteMessageRequest(
    code: number,
    data: rpc.MessageSequence,
    reply: rpc.MessageSequence,
    option: rpc.MessageOption
  ): Promise<boolean> {
    hilog.info(DOMAIN, TAG, 'onRemoteMessageRequest code=%{public}d', code);
    try {
      // Read IPC identity before yielding. SceneBoard may start discovery only.
      const uid = rpc.IPCSkeleton.getCallingUid();
      if (uid !== process.uid &&
        ((code !== CODE_CONTROL_CENTER_CLICK && code !== CODE_CONTROL_CENTER_PHONE_CLICK) ||
         bundleManager.getBundleNameByUidSync(uid) !== 'com.ohos.sceneboard')) {
        return false;
      }
      if (code === CODE_CONTROL_CENTER_CLICK || code === CODE_CONTROL_CENTER_PHONE_CLICK) {
        reply.writeInt(await this.controller.startDiscovery());
        return true;
      }
      if (code === CMD_GET_STATE) {
        reply.writeString(this.controller.getSnapshotJson());
        return true;
      }
      if (code === CMD_START_DISCOVERY) {
        const ret = await this.controller.startDiscovery();
        reply.writeInt(ret);
        return true;
      }
      if (code === CMD_STOP_DISCOVERY) {
        const ret = await this.controller.stopDiscovery();
        reply.writeInt(ret);
        return true;
      }
      if (code === CMD_CONNECT_DEVICE) {
        const raw = data.readString();
        const parsed = JSON.parse(raw || '{}');
        const ret = await this.controller.connectDevice(
          parsed.deviceId || '',
          parsed.deviceName || '',
          parsed.primaryDeviceType || ''
        );
        reply.writeInt(ret);
        return true;
      }
      if (code === CMD_DISCONNECT_DEVICE) {
        const devId = data.readString();
        const ret = await this.controller.disconnectDevice(devId || '');
        reply.writeInt(ret);
        return true;
      }
      reply.writeInt(0);
      return true;
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'onRemoteMessageRequest error: %{public}s', String(e));
      reply.writeInt(-1);
      return false;
    }
  }
}

export default class CastSourceServiceAbility extends ServiceExtensionAbilityBase {
  private controller: CastSourceController = new CastSourceController();
  private stub: CastRpcStub | null = null;

  onCreate(want: any): void {
    hilog.info(DOMAIN, TAG, 'CastSourceServiceAbility onCreate');
    this.controller.init();
    this.stub = new CastRpcStub(this.controller);
  }

  onRequest(want: any, startId: number): void {
    hilog.info(DOMAIN, TAG, 'CastSourceServiceAbility onRequest startId=%{public}d', startId);
  }

  onConnect(want: any): rpc.RemoteObject {
    hilog.info(DOMAIN, TAG, 'CastSourceServiceAbility onConnect');
    if (!this.stub) {
      this.stub = new CastRpcStub(this.controller);
    }
    return this.stub;
  }

  onDisconnect(want: any): void {
    hilog.info(DOMAIN, TAG, 'CastSourceServiceAbility onDisconnect');
  }

  onDestroy(): void {
    hilog.info(DOMAIN, TAG, 'CastSourceServiceAbility onDestroy');
    this.controller.destroy();
  }
}
