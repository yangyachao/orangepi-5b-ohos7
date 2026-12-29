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
    # SCBScenePanel.initDefaultSplit calls SCBRotateUtils.isVertical(rotation)
    # (hardcoded 0/180 = vertical) instead of containerSession.isVertical(rotation),
    # ignoring const.window.device.orientation_map=90,0,270,180 on landscape tablets.
    # Replace SCBRotateUtils load with lda a3 (60 08); sta v3 (61 03); nop x4.
    if out[0x1405a3a:0x1405a42] != bytes.fromhex('7e 62 61 03 fe 09 96 59'):
        raise ValueError('Unexpected initDefaultSplit bytecode')
    out[0x1405a3a:0x1405a42] = bytes.fromhex('60 08 61 03 d5 d5 d5 d5')
    # SCBSceneContainerSession.updateSessionRectForSplit uses SCBScreenProperty.isScreenVertical()
    # when rotate_policy==1, which hardcodes defaultScreenOrientation=0 (portrait).
    # Change jnez (+0x29) to jmp (+0x29) so it falls through to this.isVertical(rotation),
    # honoring const.window.device.orientation_map=90,0,270,180 for left-right split.
    if out[0x1860e85:0x1860e8a] != bytes.fromhex('fb 14 3f 51 29'):
        raise ValueError('Unexpected updateSessionRectForSplit bytecode')
    out[0x1860e88] = 0x4d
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
