"""Generate SceneBoard config-policy defaults. Never rewrite a user's launcher DB."""
import json
from pathlib import Path

DOCK = [
    ('filemanager', 'phone', 'MainAbility'),
    ('browser', 'entry', 'MainAbility'),
    ('camera', 'phone', 'com.ohos.camera.MainAbility'),
    ('photos', 'phone_photos', 'com.ohos.photos.MainAbility'),
    ('note', 'default', 'MainAbility'),
    ('settings', 'phone', 'com.ohos.settings.MainAbility'),
]
DESKTOP = [
    ('clock', 'phone', 'com.ohos.clock.phone'),
    ('calendar', 'entry', 'MainAbility'),
    ('calculator', 'phone', 'CalculatorAbility'),
    ('soundrecorder', 'phone', 'MainAbility'),
    ('mms', 'entry', 'com.ohos.mms.MainAbility'),
    ('players', 'phone', 'MainAbility'),
    ('intelligentscene', 'phone', 'EntryAbility'),
    ('tips', 'entry', 'EntryAbility'),
    ('updateapp', 'updateapp', 'com.ohos.updateapp.MainAbility'),
    ('emergencycommunication', 'entry', 'com.ohos.emergencycommunication.SOSEmergencyCallAbility'),
    ('smartperf', 'entry', 'MainAbility'),
    # The contacts app creates shortcut_id_01 itself. Declaring EntryAbility
    # as a second icon produces duplicate MainAbility records on first boot.
    ('contacts', 'entry', 'com.ohos.contacts.MainAbility'),
]


def defaults(*, hdmi=False):
    registered = {line.split()[0] for line in Path(__file__).with_name('installed_lcd2.txt').read_text().splitlines()}
    items = []
    columns, rows = 8, 4
    desktop = [item for item in DESKTOP if not hdmi or item[0] != 'smartperf']
    for dock, apps in [(True, DOCK), (False, desktop)]:
        for i, (app, module, ability) in enumerate(apps):
            bundle = 'com.ohos.' + app
            if bundle not in registered:
                raise ValueError(bundle)
            item = dict(bundleName=bundle, moduleName=module, abilityName=ability,
                        typeId=0, appIndex=0, container=-101 if dock else -100)
            if dock:
                item.update(column=i)
            else:
                item.update(area=[1, 1], page=0, row=i // columns, column=i % columns)
            items.append(item)
    if len(set(DOCK + desktop)) != len(items):
        raise ValueError('duplicate launcher entry')
    return {
        # LCD2 runs landscape PadLayoutRulesController directly (defaultScreenOrientation != 0).
        'desktop/grid_layout_config.json': dict(
            column=columns, row=rows, iconSize=58, space=64, spaceOfColumn=80,
            spaceOfRow=66, verticalSpace=64,
            portraitLayout=dict(spaceOfColumn=64, spaceOfRow=64)),
        'hw_launcher_default_workspace.json': dict(
            layoutDescription=dict(pageCount=1, row=rows, column=columns, maxPage=18, maxForm=80),
            layoutInfo=items),
        'gesture_dock_info.json': dict(layoutInfo=items[:len(DOCK)]),
    }


def configs(*, hdmi=False):
    return {name: json.dumps(data, indent=2) + '\n' for name, data in defaults(hdmi=hdmi).items()}
