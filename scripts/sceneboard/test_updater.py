"""Exercise the upstream entry point on a host with no device or misc writes."""
from pathlib import Path
import subprocess
import sys
import tempfile

STUBS = r"""
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <string>
#include <unistd.h>
using namespace std;
struct UpdateMessage {};
struct UpdaterPara {};
void PrintPrompts() {}
int HandleCommand(int, char**, UpdateMessage&, UpdaterPara&) {
    return getenv("FAIL_COMMAND") ? -1 : 0;
}
bool WriteUpdaterMessage(const string&, UpdateMessage&) {
    cerr << "write ";
    return !getenv("FAIL_WRITE");
}
void HandleMiscInfo(int, char**) { cerr << "callback "; }
"""


def test(source):
    main = 'int main(int argc, char **argv)'
    prefix, sep, body = source.read_text().partition(main)
    if not sep or 'WriteUpdaterPara(argc, para)' not in prefix:
        raise ValueError('unexpected updater source')
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'updater'
        subprocess.run(['c++', '-std=c++17', '-Wall', '-Werror', '-x', 'c++', '-', '-o', exe],
                       input=STUBS + main + body, text=True, check=True)
        for arg, fail, code, trace in [
            ('updater_para', '', 0, 'write callback '),
            ('updater_para', 'FAIL_COMMAND', 255, ''),
            ('updater_para', 'FAIL_WRITE', 255, 'write '),
            ('notify_update', '', 255, 'callback '),
        ]:
            result = subprocess.run([exe, arg], capture_output=True, text=True,
                                    env={fail: '1'} if fail else {}, timeout=5)
            if (result.returncode, result.stderr) != (code, trace):
                raise RuntimeError((arg, fail, result))
        print('Updater entry point passed 4 host cases')


if __name__ == '__main__':
    test(Path(sys.argv[1]) / 'utils/write_updater.cpp')
