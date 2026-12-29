import common from '@ohos.app.ability.common';
import UIExtensionContentSession from '@ohos.app.ability.UIExtensionContentSession';
import commonEventManager from '@ohos.commonEventManager';
import rpc from '@ohos.rpc';
import hilog from '@ohos.hilog';
import {
  CAST_BUNDLE_NAME,
  CAST_SERVICE_ABILITY,
  CastSnapshot,
  CMD_CONNECT_DEVICE,
  CMD_DISCONNECT_DEVICE,
  CMD_GET_STATE,
  CMD_START_DISCOVERY,
  createEmptySnapshot,
  EVENT_CLOSE_SUB_WINDOW,
  EVENT_INTERNAL_STATE,
  WfdDeviceItem,
} from '../common/CastProtocol';

const DOMAIN = 0xD004700;
const TAG = 'CastSearchPage';

const localStorage = LocalStorage.getShared();

interface ConnectableContext {
  connectServiceExtensionAbility(
    want: Record<string, string>,
    options: common.ConnectOptions
  ): number;
  disconnectServiceExtensionAbility(connection: number): Promise<void>;
  terminateSelf?(): Promise<void>;
}

@Entry(localStorage)
@Component
struct CastSearchPage {
  @State snapshot: CastSnapshot = createEmptySnapshot();
  @State serviceReady: boolean = false;
  @State statusTip: string = '正在初始化无线投屏服务…';

  private remoteProxy: rpc.IRemoteObject | null = null;
  private connectionId: number = -1;
  private subscriber: commonEventManager.CommonEventSubscriber | null = null;
  private pollTimer: number = -1;

  aboutToAppear(): void {
    this.subscribeInternalState();
    this.connectCastService();
    this.pollTimer = setInterval(() => {
      if (this.remoteProxy) {
        this.fetchState();
      }
    }, 3000);
  }

  aboutToDisappear(): void {
    if (this.pollTimer >= 0) {
      clearInterval(this.pollTimer);
      this.pollTimer = -1;
    }
    if (this.subscriber) {
      try {
        commonEventManager.unsubscribe(this.subscriber, () => {});
      } catch (e) {
        hilog.warn(DOMAIN, TAG, 'unsubscribe err: %{public}s', String(e));
      }
      this.subscriber = null;
    }
    if (this.connectionId >= 0) {
      const ctx = this.getConnectableContext();
      if (ctx) {
        ctx.disconnectServiceExtensionAbility(this.connectionId).catch(() => {});
      }
      this.connectionId = -1;
    }
    this.remoteProxy = null;
  }

  private getPageStorage(): LocalStorage | undefined {
    try {
      const shared = this.getUIContext().getSharedLocalStorage();
      if (shared) {
        return shared;
      }
    } catch (e) {
      hilog.warn(DOMAIN, TAG, 'getSharedLocalStorage error: %{public}s', String(e));
    }
    return localStorage;
  }

  private getConnectableContext(): ConnectableContext | null {
    const stored = this.getPageStorage()?.get<Object>('abilityContext');
    if (stored) {
      return stored as ConnectableContext;
    }
    const host = this.getUIContext().getHostContext();
    if (host) {
      return host as Object as ConnectableContext;
    }
    return null;
  }

  private subscribeInternalState(): void {
    const info: commonEventManager.CommonEventSubscribeInfo = {
      publisherBundleName: CAST_BUNDLE_NAME,
      events: [EVENT_INTERNAL_STATE],
    };
    commonEventManager.createSubscriber(info, (err, sub) => {
      if (err || !sub) {
        return;
      }
      this.subscriber = sub;
      commonEventManager.subscribe(sub, (subErr, data) => {
        if (subErr || !data || !data.data) {
          return;
        }
        this.applySnapshotJson(data.data);
      });
    });
  }

  private connectCastService(): void {
    const ctx = this.getConnectableContext();
    if (!ctx) {
      this.statusTip = '无法获取应用上下文';
      return;
    }
    const want: Record<string, string> = {
      'bundleName': CAST_BUNDLE_NAME,
      'abilityName': CAST_SERVICE_ABILITY,
    };
    const options: common.ConnectOptions = {
      onConnect: (elementName, remote) => {
        hilog.info(DOMAIN, TAG, 'Connected to CastSourceServiceAbility');
        this.remoteProxy = remote;
        this.serviceReady = true;
        this.fetchState().then(() => {
          if (this.snapshot.connectionState === 'idle') {
            this.triggerDiscovery();
          }
        });
      },
      onDisconnect: () => {
        hilog.info(DOMAIN, TAG, 'Disconnected from CastSourceServiceAbility');
        this.remoteProxy = null;
        this.serviceReady = false;
      },
      onFailed: (code: number) => {
        hilog.error(DOMAIN, TAG, 'Connect CastSourceServiceAbility failed: %{public}d', code);
        this.statusTip = `投屏服务连接失败 (${code})`;
      },
    };
    try {
      this.connectionId = ctx.connectServiceExtensionAbility(want, options);
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'connectServiceExtensionAbility threw: %{public}s', String(e));
      this.statusTip = '投屏服务启动异常';
    }
  }

  private applySnapshotJson(raw: string): void {
    try {
      const parsed = JSON.parse(raw) as CastSnapshot;
      if (parsed) {
        this.snapshot = parsed;
        if (parsed.connectionState === 'playing') {
          this.statusTip = `已投屏至 ${parsed.connectedDeviceName}`;
        } else if (parsed.connectionState === 'connected') {
          this.statusTip = '已直连，正在启动镜像…';
        } else if (parsed.connectionState === 'connecting') {
          this.statusTip = `正在连接 ${parsed.connectingDeviceName}…`;
        } else if (parsed.devices.length > 0) {
          this.statusTip = `发现 ${parsed.devices.length} 台可用设备`;
        } else if (parsed.isDiscovering) {
          this.statusTip = '正在搜索可用设备…';
        } else {
          this.statusTip = '点击刷新搜索可用设备';
        }
      }
    } catch (e) {
      hilog.warn(DOMAIN, TAG, 'parse snapshot error: %{public}s', String(e));
    }
  }

  private async fetchState(): Promise<void> {
    if (!this.remoteProxy) {
      return;
    }
    const data = rpc.MessageSequence.create();
    const reply = rpc.MessageSequence.create();
    const option = new rpc.MessageOption();
    try {
      await this.remoteProxy.sendMessageRequest(CMD_GET_STATE, data, reply, option);
      const json = reply.readString();
      if (json) {
        this.applySnapshotJson(json);
      }
    } catch (e) {
      hilog.warn(DOMAIN, TAG, 'fetchState error: %{public}s', String(e));
    } finally {
      data.reclaim();
      reply.reclaim();
    }
  }

  private async triggerDiscovery(): Promise<void> {
    if (!this.remoteProxy) {
      return;
    }
    this.statusTip = '正在搜索附近的电视或会议大屏…';
    const data = rpc.MessageSequence.create();
    const reply = rpc.MessageSequence.create();
    const option = new rpc.MessageOption();
    try {
      await this.remoteProxy.sendMessageRequest(CMD_START_DISCOVERY, data, reply, option);
      await this.fetchState();
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'triggerDiscovery error: %{public}s', String(e));
    } finally {
      data.reclaim();
      reply.reclaim();
    }
  }

  private async connectDevice(dev: WfdDeviceItem): Promise<void> {
    if (!this.remoteProxy) {
      return;
    }
    const data = rpc.MessageSequence.create();
    const reply = rpc.MessageSequence.create();
    const option = new rpc.MessageOption();
    try {
      data.writeString(JSON.stringify(dev));
      await this.remoteProxy.sendMessageRequest(CMD_CONNECT_DEVICE, data, reply, option);
      await this.fetchState();
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'connectDevice error: %{public}s', String(e));
    } finally {
      data.reclaim();
      reply.reclaim();
    }
  }

  private async disconnectDevice(deviceId: string): Promise<void> {
    if (!this.remoteProxy) {
      return;
    }
    const data = rpc.MessageSequence.create();
    const reply = rpc.MessageSequence.create();
    const option = new rpc.MessageOption();
    try {
      data.writeString(deviceId);
      await this.remoteProxy.sendMessageRequest(CMD_DISCONNECT_DEVICE, data, reply, option);
      await this.fetchState();
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'disconnectDevice error: %{public}s', String(e));
    } finally {
      data.reclaim();
      reply.reclaim();
    }
  }

  private closePanel(): void {
    const session = this.getPageStorage()?.get<UIExtensionContentSession>('uiExtSession');
    commonEventManager.publish(EVENT_CLOSE_SUB_WINDOW, () => {});
    if (session) {
      // Let SceneBoard's SubPageLayout own the UIExtension lifecycle during its ~1.6s close animation.
      // Calling session.terminateSelf() here kills the session before SubPageLayout unmounts,
      // leaving a blank card if the user reopens the tile before the close animation finishes.
      return;
    }
    const ctx = this.getConnectableContext();
    if (ctx && ctx.terminateSelf) {
      ctx.terminateSelf().catch((e: Object) => {
        hilog.warn(DOMAIN, TAG, 'terminateSelf error: %{public}s', String(e));
      });
    }
  }

  private isConnected(): boolean {
    return this.snapshot.connectionState === 'connected' || this.snapshot.connectionState === 'playing';
  }

  build() {
    Column({ space: 12 }) {
      // Header
      Row() {
        Column({ space: 2 }) {
          Text('无线投屏')
            .fontSize(18)
            .fontWeight(FontWeight.Bold)
            .fontColor('#182431')
          Text(this.statusTip)
            .fontSize(12)
            .fontColor('#667085')
            .maxLines(1)
            .textOverflow({ overflow: TextOverflow.Ellipsis })
        }
        .alignItems(HorizontalAlign.Start)
        .layoutWeight(1)

        Row({ space: 8 }) {
          if (this.snapshot.isDiscovering || this.snapshot.connectionState === 'connecting') {
            LoadingProgress()
              .width(20)
              .height(20)
              .color('#0A59F7')
          }
          Button('刷新')
            .enabled(this.snapshot.connectionState === 'idle')
            .fontSize(13)
            .height(32)
            .backgroundColor('#E8F0FE')
            .fontColor('#0A59F7')
            .borderRadius(16)
            .onClick(() => {
              this.triggerDiscovery();
            })
          Button('关闭')
            .fontSize(13)
            .height(32)
            .backgroundColor('#ECEEF2')
            .fontColor('#182431')
            .borderRadius(16)
            .onClick(() => {
              this.closePanel();
            })
        }
      }
      .width('100%')
      .alignItems(VerticalAlign.Center)

      // Active connected banner
      if (this.isConnected()) {
        Row() {
          Column({ space: 4 }) {
            Text(this.snapshot.connectedDeviceName || '已连接投屏设备')
              .fontSize(15)
              .fontWeight(FontWeight.Medium)
              .fontColor('#0A59F7')
            Text(this.snapshot.connectionState === 'playing' ? '正在镜像画面' : '正在启动镜像…')
              .fontSize(12)
              .fontColor('#4E5969')
          }
          .alignItems(HorizontalAlign.Start)
          .layoutWeight(1)

          Button('断开投屏')
            .fontSize(13)
            .height(32)
            .backgroundColor('#E84026')
            .fontColor('#FFFFFF')
            .borderRadius(16)
            .onClick(() => {
              this.disconnectDevice(this.snapshot.connectedDeviceId);
            })
        }
        .width('100%')
        .padding({ left: 14, right: 14, top: 12, bottom: 12 })
        .backgroundColor('#EEF4FF')
        .borderRadius(14)
        .border({ width: 1, color: '#C6DCFF' })
      }

      // Error banner
      if (this.snapshot.lastError.length > 0) {
        Text(this.snapshot.lastError)
          .fontSize(12)
          .fontColor('#D92D20')
          .width('100%')
          .padding({ left: 12, right: 12, top: 8, bottom: 8 })
          .backgroundColor('#FEF3F2')
          .borderRadius(10)
      }

      // Device list
      if (this.snapshot.devices.length > 0) {
        List({ space: 8 }) {
          ForEach(this.snapshot.devices, (dev: WfdDeviceItem) => {
            ListItem() {
              Row() {
                Column({ space: 3 }) {
                  Text(dev.deviceName || dev.deviceId)
                    .fontSize(15)
                    .fontWeight(FontWeight.Medium)
                    .fontColor('#182431')
                    .maxLines(1)
                    .textOverflow({ overflow: TextOverflow.Ellipsis })
                  Text(`Miracast · ${dev.deviceId}`)
                    .fontSize(12)
                    .fontColor('#667085')
                }
                .alignItems(HorizontalAlign.Start)
                .layoutWeight(1)

                if (this.isConnected() && this.snapshot.connectedDeviceId === dev.deviceId) {
                  Text('已连接')
                    .fontSize(13)
                    .fontWeight(FontWeight.Medium)
                    .fontColor('#0A59F7')
                    .padding({ left: 10, right: 10, top: 4, bottom: 4 })
                    .backgroundColor('#E8F0FE')
                    .borderRadius(12)
                } else if (this.snapshot.connectionState === 'connecting' &&
                  this.snapshot.connectingDeviceId === dev.deviceId) {
                  Text('连接中…')
                    .fontSize(13)
                    .fontColor('#0A59F7')
                } else {
                  Text('投屏')
                    .fontSize(13)
                    .fontWeight(FontWeight.Medium)
                    .fontColor('#FFFFFF')
                    .padding({ left: 12, right: 12, top: 5, bottom: 5 })
                    .backgroundColor('#0A59F7')
                    .borderRadius(14)
                }
              }
              .width('100%')
              .padding({ left: 14, right: 14, top: 12, bottom: 12 })
              .backgroundColor('#FFFFFF')
              .borderRadius(14)
              .onClick(() => {
                if (this.isConnected() && this.snapshot.connectedDeviceId === dev.deviceId) {
                  this.disconnectDevice(dev.deviceId);
                } else if (this.snapshot.connectionState !== 'connecting') {
                  this.connectDevice(dev);
                }
              })
            }
          }, (dev: WfdDeviceItem) => dev.deviceId)
        }
        .width('100%')
        .layoutWeight(1)
        .scrollBar(BarState.Auto)
      } else {
        Column({ space: 10 }) {
          Text(this.snapshot.connectionState === 'connecting' ? '正在建立无线直连…' :
            (this.isConnected() ? '请在上方管理当前连接' :
              (this.snapshot.isDiscovering ? '正在搜索附近可投屏设备…' : '暂未发现可用设备')))
            .fontSize(14)
            .fontWeight(FontWeight.Medium)
            .fontColor('#4E5969')
          Text('请确认电视或会议大屏已打开无线投屏 / Miracast 接收页面')
            .fontSize(12)
            .fontColor('#86909C')
            .textAlign(TextAlign.Center)
          if (!this.isConnected()) {
            Button(this.snapshot.connectionState === 'connecting' ? '取消连接' : '重新搜索')
              .fontSize(13)
              .height(34)
              .backgroundColor('#0A59F7')
              .fontColor('#FFFFFF')
              .borderRadius(17)
              .onClick(() => {
                if (this.snapshot.connectionState === 'connecting') {
                  this.disconnectDevice(this.snapshot.connectingDeviceId);
                } else if (this.snapshot.connectionState === 'idle') {
                  this.triggerDiscovery();
                }
              })
          }
        }
        .width('100%')
        .layoutWeight(1)
        .justifyContent(FlexAlign.Center)
        .alignItems(HorizontalAlign.Center)
      }
    }
    .width('100%')
    .height('100%')
    .padding(16)
    .backgroundColor('#F5F7FA')
    .borderRadius(20)
  }
}
