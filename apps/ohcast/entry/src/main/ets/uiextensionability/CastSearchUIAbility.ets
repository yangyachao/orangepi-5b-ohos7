import UIExtensionAbility from '@ohos.app.ability.UIExtensionAbility';
import UIExtensionContentSession from '@ohos.app.ability.UIExtensionContentSession';
import Want from '@ohos.app.ability.Want';
import hilog from '@ohos.hilog';

const DOMAIN = 0xD004700;
const TAG = 'CastSearchUIAbility';

export default class CastSearchUIAbility extends UIExtensionAbility {
  onCreate(): void {
    hilog.info(DOMAIN, TAG, 'CastSearchUIAbility onCreate');
  }

  onSessionCreate(want: Want, session: UIExtensionContentSession): void {
    hilog.info(DOMAIN, TAG, 'CastSearchUIAbility onSessionCreate');
    const storage = new LocalStorage();
    storage.setOrCreate<UIExtensionContentSession>('uiExtSession', session);
    storage.setOrCreate<Object>('abilityContext', this.context);
    try {
      session.loadContent('pages/CastSearchPage', storage);
    } catch (e) {
      hilog.error(DOMAIN, TAG, 'loadContent failed: %{public}s', String(e));
    }
  }

  onSessionDestroy(session: UIExtensionContentSession): void {
    hilog.info(DOMAIN, TAG, 'CastSearchUIAbility onSessionDestroy');
  }

  onDestroy(): void {
    hilog.info(DOMAIN, TAG, 'CastSearchUIAbility onDestroy');
  }
}
