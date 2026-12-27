"""Exercise the boot decision with isolated SettingsData tables, never a real board."""
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest


class GuideTest(unittest.TestCase):
    def test_boot(self):
        here = Path(__file__).parent
        config = json.loads((here / 'lcd2-guide.cfg').read_text())
        service, = config['services']
        job, = config['jobs']
        self.assertEqual(job['cmds'], ['start ' + service['name']])
        self.assertEqual(service['once'], 1)
        self.assertEqual(service['permission'], ['ohos.permission.START_ABILITIES_FROM_BACKGROUND'])
        self.assertEqual(service['path'], ['/system/bin/sh', '/system/etc/lcd2-guide.sh'])
        script = (here / 'lcd2-guide.sh').read_text()
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'test.db'
            script = script.replace('/system/bin/sqlite3', 'sqlite3').replace('/system/bin/aa', './mock-aa')
            script = script.replace('/system/bin/sleep 2', ':')
            script = '\n'.join('db=./test.db' if line.startswith('db=') else line
                               for line in script.splitlines())

            mock = Path(tmp) / 'mock-aa'
            mock.write_text('#!/bin/sh\necho "$*" >> calls\necho start ability successfully.\n')
            mock.chmod(0o700)
            calls = Path(tmp) / 'calls'

            def check(code=0, expected=''):
                calls.write_text('')
                result = subprocess.run(['sh', '-c', script], cwd=tmp, text=True,
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(calls.read_text().splitlines(), [expected] if expected else [])

            check(1)
            con = sqlite3.connect(db)
            try:
                con.execute('CREATE TABLE SETTINGSDATA(KEYWORD, VALUE)')
                check(1)
                con.execute('CREATE TABLE USER_SETTINGSDATA_SECURE_100(KEYWORD, VALUE)')
                launch = 'start -b com.ohos.startup_guide -a com.ohos.startupguide.MainAbility'
                check(0, launch)
                with con:
                    con.execute("INSERT INTO SETTINGSDATA VALUES ('device_provisioned', '0')")
                check(0, launch)
                mock.write_text('#!/bin/sh\necho "$*" >> calls\necho error: failed to start ability.\n')
                check(2, launch)
                mock.write_text('#!/bin/sh\necho "$*" >> calls\nexit 1\n')
                check(2, launch)
                with con:
                    con.execute("UPDATE SETTINGSDATA SET VALUE='1'")
                check()
                with con:
                    con.execute("DELETE FROM SETTINGSDATA")
                    con.execute("INSERT INTO USER_SETTINGSDATA_SECURE_100 VALUES ('user_setup_complete','1')")
                check()
            finally:
                con.close()


if __name__ == '__main__':
    unittest.main()
