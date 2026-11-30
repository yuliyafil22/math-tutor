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
    dataset: {}, style: {}, value: '', textContent: '', innerHTML: '', children: [], hidden: false,
    classList: {add() {}, remove() {}, toggle() {return true;}},
    setAttribute() {},
    prepend(child) {this.children.unshift(child); child.parentElement=this;}, appendChild(child) {this.children.push(child); child.parentElement = this; return child;},
    replaceChildren(...children) {this.children = children; this.innerHTML = '';},
    querySelectorAll() {return [];},
    querySelector() {return {disabled: false,dataset:{}};},
    addEventListener() {}, reportValidity() {return true;}, reset() {}, remove() {},
  };
}
const storage = new Map();
const context = vm.createContext({
  console, JSON, Date, String, Number, Set, Math, Promise,
  sessionStorage: {getItem: k => storage.get(k) || null, setItem: (k,v) => storage.set(k,v), removeItem: k => storage.delete(k)},
  localStorage: {getItem: () => null, setItem() {}},
  window: {speechSynthesis: {cancel() {}, getVoices() {return [];}}, confirm: () => true, addEventListener() {}},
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
vm.runInContext(fs.readFileSync(path.join(base,'frontend/tutor-avatar.js'),'utf8'),context);
run('initTutorAvatar()');
assert.equal(elements.get('tutor-brand-avatar').children.length,1);
assert.equal(elements.get('tutor-avatar-host').children[0].dataset.state,'idle');
run('isListening=true;syncTutorAvatar()');
assert.equal(elements.get('tutor-avatar-host').dataset.state,'listen');
run("isListening=false;speechState='playing';syncTutorAvatar()");
assert.equal(elements.get('tutor-avatar-host').dataset.state,'explain');
run("speechState='paused';isOpeningTopic=true;syncTutorAvatar()");
assert.equal(elements.get('tutor-avatar-host').dataset.state,'think');
run('isOpeningTopic=false;syncTutorAvatar()');
assert.equal(elements.get('tutor-avatar-host').dataset.state,'idle');
context.sample=element();
run("decorateTutorMessage(sample,'support')");
assert.equal(context.sample.children[0].children[0].dataset.state,'support');
assert.equal(context.sample.children[0].children[1].textContent,'AI-тьютор');
const css=fs.readFileSync(path.join(base,'frontend/tutor-avatar.css'),'utf8');
assert.match(css,/prefers-reduced-motion/);
for(const name of ['pt-ring','pt-think','pt-talk','pt-smile','pt-wink']) assert.ok(css.includes('@keyframes '+name));
assert.ok(!fs.readFileSync(path.join(base,'frontend/favicon.svg'),'utf8').includes('панда'));
console.log('Avatar checks passed: real UI state transitions, message decoration, motion preferences and favicon.');
