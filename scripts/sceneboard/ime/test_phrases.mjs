// Node 24+, pass the prepared KikaInput source root.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { join } from 'node:path';
const source = join(process.argv[2], 'entry/src/main/ets/model');
const ets = name => readFileSync(join(source, name + '.ets'), 'utf8');
const code = ['Pinyin', 'Phrases', 'Composition'].map(ets).join('\n').replace(/^import .*$/gm, '');
const { candidatesFor: get, remaining, phrases, syllables, MAX_SPELLING } =
  await import('data:text/javascript;base64,' + Buffer.from(stripTypeScriptTypes(code)).toString('base64'));
for (const [key, words] of Object.entries(phrases)) {
  assert.ok(key.length <= MAX_SPELLING);
  assert.deepEqual(get(key).slice(0, words.length), words);
  for (const word of words) assert.equal(remaining(key, word), '');
}
for (const [key, letters] of Object.entries(syllables)) {
  const choices = get(key);
  for (const letter of letters) assert.ok(choices.includes(letter));
}
for (const [key, word] of Object.entries({ nihao: '你好', lanya: '蓝牙', lanyashubiao: '蓝牙鼠标',
  bendiyinyue: '本地音乐', chongxinlianjie: '重新连接', chongmingming: '重命名',
  fenbianlv: '分辨率', lvse: '绿色', funvjie: '妇女节', houtaitanchuang: '后台弹窗',
  huanyuan: '还原', tiaoshi: '调试', yinhangka: '银行卡', jisuanqi: '计算器',
  pingmuluzhi: '屏幕录制', shurufa: '输入法', zhinenggongshui: '智能供水' })) {
  assert.equal(get(key)[0], word);
}
assert.ok(get('nihao').includes('你'));
assert.equal(remaining('nihao', '你'), 'hao');
assert.equal(remaining('nihaoz', '你好'), 'z');
assert.deepEqual(get(''), []);
assert.deepEqual(get('zzz'), []);
assert.doesNotThrow(() => get('constructor'));
console.log(Object.keys(phrases).length, 'phrase keys and', Object.keys(syllables).length, 'syllables passed');

// Exercise the actual controller methods with an isolated storage and editor.
const sourceText = ets('KeyboardController');
const methods = ['compose', 'typeLetter', 'deleteForward', 'insertText'].map(name => {
  const start = sourceText.indexOf('  public ' + name + '(');
  assert.ok(start >= 0);
  return sourceText.slice(start, sourceText.indexOf('\n  }', start) + 4);
});
const harness = code + `
const isDebug = false;
export const AppStorage = new Map();
AppStorage.setOrCreate = AppStorage.set;
export class Handler {
${methods.join('\n')}
}`;
const { Handler, AppStorage } = await import('data:text/javascript;base64,' +
  Buffer.from(stripTypeScriptTypes(harness)).toString('base64'));
const handler = new Handler();
let committed = '';
handler.mTextInputClient = { insertText: value => { committed += value; } };
const type = text => [...text].forEach(c => handler.typeLetter(c));
AppStorage.set('chinese', true);
type('lanyashubiax');
handler.deleteForward(1);
type('o');
handler.insertText(' ');
assert.equal(committed, '蓝牙鼠标');
type('nihao');
handler.insertText('你');
assert.equal(AppStorage.get('spelling'), 'hao');
handler.insertText('好');
assert.equal(AppStorage.get('spelling'), '');
AppStorage.set('chinese', false);
type('abc123');
assert.equal(committed, '蓝牙鼠标你好abc123');
console.log('Composition, backspace, space, prefix selection and direct input passed');
