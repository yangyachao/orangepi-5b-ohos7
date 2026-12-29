"""Offline regression cases for the LCD2 desktop checks."""
from copy import deepcopy
import unittest

from check_workspace import check
from workspace import defaults


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        files = defaults()
        items = files['hw_launcher_default_workspace.json']['layoutInfo']
        grid = files['desktop/grid_layout_config.json']
        layout = files['hw_launcher_default_workspace.json']['layoutDescription']
        self.assertEqual((grid['column'], grid['row']), (8, 4))
        self.assertEqual((layout['column'], layout['row']), (8, 4))
        desktop = [i for i in items if i['container'] == -100]
        self.assertEqual([(i['row'], i['column']) for i in desktop],
                         [divmod(i, 8) for i in range(len(desktop))])
        dock = [item for item in items if item['container'] == -101]
        self.assertNotIn('com.ohos.locationdialog', {i['bundleName'] for i in items})
        self.assertEqual(len(dock), 6)
        self.assertEqual(dock, files['gesture_dock_info.json']['layoutInfo'])
        self.assertEqual(sum(i['bundleName'] == 'com.ohos.contacts' for i in items), 1)
        rows = [[i['bundleName'], i['moduleName'], i['abilityName'], i['container'],
                 0, i['column'], i.get('row', 0), 0, ''] for i in items]
        rows.append(['com.ohos.contacts', 'entry', 'com.ohos.contacts.MainAbility',
                     -100, 0, 4, 1, 7, 'shortcut_id_01'])
        self.first = dict(boot='a', version='test', rows=rows)
        self.second = deepcopy(self.first)
        self.second['boot'] = 'b'

    def test_snapshot(self):
        self.assertFalse(check(self.first))
        self.second['rows'].reverse()
        self.assertFalse(check(self.second, self.first))

    def test_overlap(self):
        self.second['rows'][-1][5:7] = self.second['rows'][-2][5:7]
        self.assertTrue(check(self.second))

    def test_missing_shortcut(self):
        self.second['rows'].pop()
        self.assertTrue(check(self.second))

    def test_reorder(self):
        self.second['rows'][0][5], self.second['rows'][1][5] = 1, 0
        self.assertTrue(check(self.second))

    def test_move_or_no_reboot(self):
        self.assertTrue(check(self.first, self.first))
        self.second['rows'][-1][5] = 3
        self.assertTrue(check(self.second, self.first))


if __name__ == '__main__':
    unittest.main()
