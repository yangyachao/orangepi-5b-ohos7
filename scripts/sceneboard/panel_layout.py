"""LCD2 adaptation of ControlCenterComponent.buildTopToggleArray in OH7 20000048.

The upstream HAP has no ArkTS sources. Keep the original media path and the
original row packer. Without media, pass the complete edit order to the packer
so combined_slider (2x2) and two 2x1 network cards share a row.
"""
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from zipfile import ZipFile
import zlib

HAP_SHA = 'cffcc5ebc3ee4d587d5566c875900b2598c1486a690d24cbe05a2f04387db786'
ABC_SHA = '4866846a48fa6247ce48edf449fc306c5ce1a2f19f7338f6377621c5130b1549'
ENTRY = 'ets/modules.abc'
START, PACK = 0xbb35d5, 0xbb364b


def patch(data):
    if hashlib.sha256(data).hexdigest() != ABC_SHA:
        raise ValueError('Unexpected SceneBoard bytecode, review the layout method again')
    # v0=0, accumulator=toggleData.topToggle. MEDIA_ROW_TOP_TOGGLES
    # is [MEDIA_ITEM_NAME, COMBINED_SLIDER]. Reuse the local constant
    # pool entry for includes and the free inline cache slots 4..9.
    code = bytearray.fromhex(
        '61 02 '           # sta v2 (saved order)
        '7e 31 61 01 '     # ldexternalmodulevar MEDIA_ROW_TOP_TOGGLES; sta v1
        'fe 09 0a 4d '     # throw.undefinedifholewithname
        '60 00 37 04 01 '  # lda v0; ldobjbyvalue 4, v1
        '61 04 60 02 '     # sta v4 (media key); lda v2
        '42 06 67 7b '     # ldobjbyname 6, includes
        '2e 08 02 04 '     # callthis1 8, v2, v4
        '51 08 '           # jnez media
        '05 09 61 03 '     # createemptyarray 9; sta v3 (rows)
    )
    code.extend((0x4d, PACK - START - len(code)))  # jmp pack
    # Media: keep both original filters and creation of the row array.
    # The media row is known nonempty, so its length check is redundant.
    code.extend(data[0xbb35f6:0xbb3632])
    code.extend(bytes([0xd5]) * (0xbb3641 - START - len(code)))  # nop
    if START + len(code) != 0xbb3641:
        raise ValueError('Unexpected branch span')
    out = bytearray(data)
    out[START:0xbb3641] = code
    # TopToggleRow.initialRender selects loadFixedLayout when any item
    # is in MEDIA_ROW_TOP_TOGGLES. Match only MEDIA_ITEM_NAME here.
    # The following brightness/sound tests remain intact. A combined
    # slider then selects loadCombinedLayout (slider + vertical column).
    out[0xbd5f83:0xbd5f95] = bytes.fromhex(
        '7e 07 61 00 fe 09 0a 48 '  # FASlotName, guard
        '60 00 42 00 63 82 '        # lda v0; ldobjbyname MEDIA_ITEM_NAME
        '28 02 04 d5'               # stricteq 2, a3; nop
    )
    # LCD2 runs phone_sceneboard with rotate_policy=1 and fixed_rotation=0 on a
    # 1280x800 landscape display (phyrotation.offset=90, orientation_map=90,0,270,180).
    # 1) Mark defaultScreenOrientation non-zero (landscape-at-0) in SCBScreenProperty
    #    and SCBScreenSession constructors so isScreenVertical() and all 15
    #    defaultScreenOrientation===0 checks (keyboard, split, navbar, desktop,
    #    lockscreen, animations) treat rotation=0 as landscape.
    if out[0x18ae1fc:0x18ae203] != bytes.fromhex('60 00 43 10 eb 4b 03'):
        raise ValueError('Unexpected SCBScreenProperty defaultScreenOrientation bytecode')
    out[0x18ae1fc:0x18ae1fe] = bytes.fromhex('02 d5')  # ldtrue; nop (preserves v0=0)
    if out[0x18ae9b2:0x18ae9b9] != bytes.fromhex('60 01 43 04 eb 4b 00'):
        raise ValueError('Unexpected SCBScreenSession defaultScreenOrientation bytecode')
    out[0x18ae9b2:0x18ae9b4] = bytes.fromhex('02 d5')  # ldtrue; nop (preserves v1=0)
    # 2) Align SCBRotateUtils.isVertical(rotation) with landscape-at-0 (vertical = 90|270)
    #    so initDefaultSplit and panel animators treat rotation=0 as landscape.
    if out[0x1460210:0x1460218] != bytes.fromhex('7e 02 61 00 fe 09 ac 44') or out[0x1460257] != 0x64:
        raise ValueError('Unexpected SCBRotateUtils.isVertical bytecode')
    rot_vert = bytes.fromhex(
        '62 5a 00 00 00 '  # ldai 90
        '28 02 04 '        # stricteq 0x2, a3
        '61 00 '           # sta v0
        'fb 13 03 '        # callruntime.istrue 0x3
        '51 0c '           # jnez ret
        '62 0e 01 00 00 '  # ldai 270
        '28 06 04 '        # stricteq 0x6, a3
        '61 00 '           # sta v0
        '60 00 64'         # lda v0; return
    )
    out[0x1460210:0x1460258] = rot_vert + bytes([0xd5]) * (0x1460258 - 0x1460210 - len(rot_vert))
    # 3) Align RecentDisplayManager.isScreenVertical() with landscape-at-0 (vertical = 90|270)
    #    so Recents card scaling and layout use tablet landscape geometry.
    if out[0xf0a3d4:0xf0a3dc] != bytes.fromhex('60 04 42 00 9b 8a 61 00') or out[0xf0a411] != 0x64:
        raise ValueError('Unexpected RecentDisplayManager.isScreenVertical bytecode')
    rec_vert = bytes.fromhex(
        '60 04 42 00 9b 8a 61 01 '  # lda a2; ldobjbyname realRotateAngle; sta v1
        '62 5a 00 00 00 '           # ldai 90
        '28 04 01 '                 # stricteq 0x4, v1
        '61 00 '                    # sta v0
        'fb 13 05 '                 # callruntime.istrue 0x5
        '51 0c '                    # jnez ret
        '62 0e 01 00 00 '           # ldai 270
        '28 0a 01 '                 # stricteq 0xa, v1
        '61 00 '                    # sta v0
        '60 00 64'                  # lda v0; return
    )
    out[0xf0a3d4:0xf0a412] = rec_vert + bytes([0xd5]) * (0xf0a412 - 0xf0a3d4 - len(rec_vert))
    # 4) In SCBScenePersistent.recoverToContainerSession, ignore stale persisted
    #    rotation (e.g. 270 from older builds/configs) on fixed-rotation LCD2 so
    #    recovered missions inherit 1280x800 and currentRotation=0 instead of
    #    staying permanently locked sideways when fixed_rotation=0 skips rotation.
    if (out[0x186a916:0x186a920] != bytes.fromhex('60 01 42 18 d2 44 2e 1a 01 09') or
            out[0x186a944:0x186a946] != bytes.fromhex('60 09')):
        raise ValueError('Unexpected SCBScenePersistent.recoverToContainerSession bytecode')
    out[0x186a916:0x186a920] = bytes.fromhex('62 00 00 00 00 61 02 d5 d5 d5')  # ldai 0; sta v2; nop x3
    out[0x186a944:0x186a946] = bytes.fromhex('60 02')                          # lda v2 (0)
    struct.pack_into('<I', out, 8, zlib.adler32(out[12:]))
    return bytes(out)


def check(original, signed):
    if hashlib.sha256(original.read_bytes()).hexdigest() != HAP_SHA:
        raise ValueError('Wrong upstream SceneBoard package')
    with ZipFile(original) as base, ZipFile(signed) as result:
        if base.namelist() != result.namelist():
            raise ValueError('Unexpected SceneBoard package members')
        for name in base.namelist():
            expected = base.read(name)
            if result.read(name) != (patch(expected) if name == ENTRY else expected):
                raise ValueError('Unexpected content in ' + name)


def build(root, dest):
    original = root / 'applications/standard/hap/sceneboard/SceneBoard.hap'
    if hashlib.sha256(original.read_bytes()).hexdigest() != HAP_SHA:
        raise ValueError('Not the pinned upstream SceneBoard package')
    tools = root / 'developtools/hapsigner/dist'
    config = (root / 'build/ohos_var.gni').read_text()
    pw = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
          ('default_hap_private_key_path', 'default_keystore_password')]

    def run(*args):
        proc = subprocess.run(['java', '-jar', tools / 'hap-sign-tool.jar', *args], capture_output=True)
        if proc.returncode:
            raise RuntimeError('SceneBoard signing tool failed: ' + args[0])

    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        unsigned, signed = folder / 'unsigned.hap', folder / 'signed.hap'
        def verify(hap, label):
            cert, profile = folder / (label + '.cer'), folder / (label + '.p7b')
            run('verify-app', '-inFile', hap, '-outCertChain', cert, '-outProfile', profile)
            return cert.read_bytes(), profile.read_bytes()

        identity = verify(original, 'base')
        # The board kit supplies the matching key, but its default certificate
        # is a different issuance. The signer expects CA first, leaf last.
        chain = re.findall(rb'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', identity[0], re.S)
        (folder / 'chain.pem').write_bytes(b'\n'.join(reversed(chain)) + b'\n')
        with ZipFile(original) as base, ZipFile(unsigned, 'w') as out:
            for info in base.infolist():
                data = base.read(info)
                out.writestr(info, patch(data) if info.filename == ENTRY else data)
        run('sign-app', '-keyAlias', 'OpenHarmony Application Release', '-signAlg', 'SHA256withECDSA',
            '-mode', 'localSign', '-appCertFile', folder / 'chain.pem',
            '-profileFile', folder / 'base.p7b', '-inFile', unsigned, '-outFile', signed,
            '-keystoreFile', tools / 'OpenHarmony.p12', '-keyPwd', pw[0], '-keystorePwd', pw[1])
        if verify(signed, 'result') != identity:
            raise ValueError('SceneBoard certificate chain or profile changed')
        check(original, signed)
        signed.rename(dest)


if __name__ == '__main__':
    import sys
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
