// Offline browser-state tests with a small DOM stub; no server or external network.
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const base = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(base, 'frontend/index.html'), 'utf8');
const inline = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const family = fs.readFileSync(path.join(base, 'frontend/family.js'), 'utf8');
const elements = new Map();
function element() {
  return {
    style: {}, value: '', textContent: '', innerHTML: '', children: [], hidden: false,
    classList: {add() {}, remove() {}, toggle() {return true;}},
    setAttribute() {},
    appendChild(child) {this.children.push(child); child.parentElement = this; return child;},
    replaceChildren(...children) {this.children = children; this.innerHTML = '';},
    querySelectorAll() {return [];},
    querySelector() {return {disabled: false};},
    reportValidity() {return true;}, reset() {}, remove() {},
  };
}
const storage = new Map();
const context = vm.createContext({
  console, JSON, Date, String, Number, Set, Math, Promise,
  sessionStorage: {getItem: k => storage.get(k) || null, setItem: (k,v) => storage.set(k,v), removeItem: k => storage.delete(k)},
  localStorage: {getItem: () => null, setItem() {}},
  window: {speechSynthesis: {cancel() {}, getVoices() {return [];}}, confirm: () => true},
  document: {
    getElementById(id) {if (!elements.has(id)) elements.set(id, element()); return elements.get(id);},
    createElement: () => element(),
    querySelector: selector => selector === '.sidebar' ? element() : null, querySelectorAll: () => [],
  },
  fetch: async () => {throw new Error('Unexpected request');},
});
vm.runInContext(inline, context);
vm.runInContext(family, context);
const run = code => vm.runInContext(code, context);
const timers = new Map(); let timerId=0, sends=0;
context.setTimeout = (callback,ms) => {timers.set(++timerId,{callback,ms});return timerId;};
context.clearTimeout = id => timers.delete(id);
class FakeRecognition {
  start() {this.onstart?.();}
  stop() {this.stops=(this.stops||0)+1;}
  abort() {this.aborted=true;}
  result(...parts) {this.onresult({results:parts.map(text=>[{transcript:text}])});}
}
context.window.SpeechRecognition=FakeRecognition;
vm.runInContext(fs.readFileSync(path.join(base,'frontend/voice-input.js'),'utf8'),context);
run("currentStudent={id:'a'};currentTopic={id:102};lessonReady=true;askQuestion=()=>{};");
context.sent=()=>sends++;
run('askQuestion=sent;toggleVoiceInput()');
let engine=run('recognition');
assert.equal(engine.continuous,true); assert.equal(engine.interimResults,true);
assert.equal(elements.get('voice-input-btn').textContent,'⏹ Закончить запись');
engine.result('Почему'); engine.result('Почему числа'); engine.result('Почему числа','называются натуральными');
assert.equal(elements.get('question-input').value,'Почему числа называются натуральными');
assert.equal(sends,0); assert.equal(run('isListening'),true);
assert.equal(elements.get('send-question-btn').disabled,true);
run('toggleVoiceInput()');
assert.equal(engine.stops,1); assert.equal(run('isListening'),true);
engine.result('Почему числа','называются натуральными?');
engine.onend();
assert.equal(run('isListening'),false);
assert.equal(elements.get('question-input').readOnly,false);
assert.equal(elements.get('send-question-btn').disabled,false);
assert.match(elements.get('voice-input-status').textContent,/Проверь вопрос/);
assert.equal(timers.size,0); assert.equal(sends,0);
// A late microphone end must not re-enable controls for a loading topic.
run('toggleVoiceInput();isOpeningTopic=true;syncLessonControls()');
engine=run('recognition');engine.onend();
assert.equal(elements.get('voice-input-btn').disabled,true);
assert.equal(elements.get('send-question-btn').disabled,true);
run('isOpeningTopic=false;syncLessonControls()');
// A second recording appends to the edited draft; browser end preserves it.
elements.get('question-input').value='Мой вопрос:';
run('toggleVoiceInput()'); engine=run('recognition'); engine.result('Что такое луч?');engine.onend();
assert.equal(elements.get('question-input').value,'Мой вопрос: Что такое луч?');
assert.equal(sends,0);
// Late events from a previous topic must not overwrite the next child's field.
run('toggleVoiceInput()');engine=run('recognition');
run('cancelVoiceInput();studentEpoch++;currentStudent={id:"b"}');
elements.get('question-input').value='Другой ребёнок';
engine.result('Запоздалый текст');engine.onend();
assert.equal(elements.get('question-input').value,'Другой ребёнок');assert.ok(engine.aborted);
// Silence stops recording; no transcript is sent.
run('toggleVoiceInput()');engine=run('recognition');
[...timers.values()].find(t=>t.ms===20000).callback();engine.onend();
assert.match(elements.get('voice-input-status').textContent,/Не удалось услышать/);
// Permission denial and a missing end event both recover the controls.
run('toggleVoiceInput()');engine=run('recognition');engine.onerror({error:'not-allowed'});
assert.match(elements.get('voice-input-status').textContent,/Нет доступа/);
assert.equal(run('isListening'),false);assert.equal(timers.size,0);
run('toggleVoiceInput()');engine=run('recognition');engine.result('Сохранённый текст');run('stopVoiceInput()');
[...timers.values()].find(t=>t.ms===4000).callback();
assert.equal(run('isListening'),false);assert.ok(engine.aborted);assert.equal(timers.size,0);
delete context.window.SpeechRecognition;
run('toggleVoiceInput()');
assert.match(elements.get('voice-input-status').textContent,/не поддерживается/);
console.log('Voice checks passed: cumulative/interim text, no auto-send, final results after stop, manual review, natural end, topic isolation, silence, permission denial, stop timeout and unsupported browser.');
