"""Generate the offline IME vocabulary from OpenHarmony applications/standard.
Run with python3 make_phrases.py /path/to/applications/standard > labels.txt
then python3 make_phrases.py --convert labels.txt > Phrases.ets (ICU uconv).
"""
import collections
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

def labels(root):
    terms = collections.Counter()
    for app in sorted(root.iterdir()):
        if app.name in ('app_samples', 'hap'):
            continue
        for file in sorted(app.rglob('zh_CN/element/string.json')):
            if 'test' in str(file.relative_to(root)).lower():
                continue
            for word in re.findall(r'"value"\s*:\s*"([一-鿿]{2,6})"', file.read_text(encoding='utf-8')):
                terms[word] += 1
    if len(terms) < 100:
        raise ValueError('missing application translations')
    print('\n'.join(word for word, _ in terms.most_common()))

def spelling(word, reading):
    # Preserve the diaeresis before discarding tones. The keyboard uses v
    # for ü but its single-syllable table uses lue/nue for lüe/nüe.
    plain = unicodedata.normalize('NFD', reading.lower()).replace('u\u0308', 'v')
    parts = ''.join(c for c in plain if not unicodedata.combining(c)).split()
    if len(parts) != len(word):
        raise ValueError(f'Cannot align {word} with {reading}')
    for i, char in enumerate(word):
        pair = word[i:i + 2]
        if char == '重' and pair in ('重复', '重新', '重置', '重名', '重命', '重启', '重发',
                                     '重试', '重建', '重阳', '重庆'):
            parts[i] = 'chong'
        elif char == '长':
            parts[i] = 'zhang' if pair == '长辈' else 'chang'
        elif char == '调' and pair in ('调节', '调亮', '调暗', '调整', '调试', '调色'):
            parts[i] = 'tiao'
        elif char == '行' and word[i-1:i+1] in ('银行', '排行'):
            parts[i] = 'hang'
        elif pair == '了解':
            parts[i] = 'liao'
        elif pair == '主角':
            parts[i+1] = 'jue'
        elif char == '乐' and word[i-1:i+1] == '音乐':
            parts[i] = 'yue'
        elif pair == '朝霞':
            parts[i] = 'zhao'
        else:
            parts[i] = {'地': 'di', '率': 'lv', '还': 'huan', '弹': 'tan',
                        '校': 'jiao', '藏': 'cang'}.get(char, parts[i])
    return ''.join({'lve': 'lue', 'nve': 'nue'}.get(x, x) for x in parts)


def convert(path):
    words = path.read_text().splitlines()
    output = subprocess.run(['uconv', '-x', 'Han-Latin'],
                            text=True, input='\n'.join(' '.join(w) for w in words), capture_output=True, check=True)
    keys = output.stdout.splitlines()
    assert len(keys) == len(words)
    phrases = collections.defaultdict(list)
    # Keep common phrases ahead of less frequent homophones.
    for pair in (
        "nihao:你好 xiexie:谢谢 zaijian:再见 zaoshanghao:早上好 wanshanghao:晚上好 "
        "nihaoshijie:你好世界 zhongguo:中国 zhongwen:中文 shurufa:输入法 pinyin:拼音 "
        "lanya:蓝牙 lanyashubiao:蓝牙鼠标 yinyue:音乐 lianjie:连接 wangluo:网络 "
        "wuxianwangluo:无线网络 shezhi:设置 xitongshezhi:系统设置 xitongdaohang:系统导航 "
        "kaiyuanhongmeng:开源鸿蒙 pingbandiannao:平板电脑 wenjianguanli:文件管理 liulanqi:浏览器 "
        "zhinenggongshui:智能供水 shuibeng:水泵 yali:压力 liuliang:流量 luping:录屏 "
        "jisuanqi:计算器 wenjianjia:文件夹 dizhi:地址 dizhilan:地址栏 erweima:二维码 "
        "zhanghao:账号 mima:密码 denglu:登录 tuichu:退出 shebei:设备 daohang:导航 "
        "lianxiren:联系人 wode:我的 shouye:首页 tupian:图片 shipin:视频 yinpin:音频 "
        "xiangji:相机 zhaopian:照片 tuku:图库 shizhong:时钟 rili:日历 naozhong:闹钟 "
        "pingmu:屏幕 jianpan:键盘 diannao:电脑 fuchuang:浮窗 fenping:分屏 xuanfuchuang:悬浮窗 "
        "wuxian:无线 dianliang:电量 banben:版本 shebeimingcheng:设备名称 changan:长按 "
        "chongqi:重启 xiazai:下载 chongxinqidong:重新启动 pingmuluzhi:屏幕录制"
    ).split():
        key, word = pair.split(':')
        phrases[key].append(word)
    for key, word in zip(keys, words):
        key = spelling(word, key)
        if re.fullmatch('[a-z]{2,24}', key) and word not in phrases[key]:
            phrases[key].append(word)
    print('// OpenHarmony applications/standard zh_CN labels (Apache-2.0). See make_phrases.py.')
    print('export const phrases: Record<string, string[]> = {')
    for key, values in sorted(phrases.items()):
        print("  '%s': %s," % (key, json.dumps(values, ensure_ascii=False)))
    print('};')

if __name__ == '__main__':
    if sys.argv[1] == '--convert':
        convert(Path(sys.argv[2]))
    else:
        labels(Path(sys.argv[1]))
