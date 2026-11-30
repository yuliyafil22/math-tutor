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

run("ray={type:'choice',text:'На координатном луче отметь число 15.',options:['20','5','15','10'],correct:'15',correct_format:'value',number_line:{ticks:[0,5,10,15,20]}}");
const rendered=run('numberLineHtml(ray,2)');
assert.equal((rendered.match(/type="radio"/g)||[]).length,4);
assert.ok(rendered.includes('name="q2"'));
assert.ok(rendered.includes('Точка C, координата 15'));
assert.ok(rendered.includes('number-line-axis'));
assert.equal(run("isAnswerCorrect(ray,'15')"),true);assert.equal(run("isAnswerCorrect(ray,'10')"),false);
const result=run("renderResultOptions(ray,'10')");assert.ok(result.includes('line-correct'));assert.ok(result.includes('line-selected'));
assert.ok(result.includes('disabled'));assert.ok(!result.includes('name="q-1"'),'Readonly diagrams must not uncheck each other');
assert.equal(run("numberLineHtml({...ray,number_line:{ticks:[0,5,9,15,20]}},0)"),'');
assert.equal(run("numberLineHtml({...ray,options:['<img>','5','15','10']},0)"),'');
console.log('Coordinate-ray UI passed: four aligned choices, shuffled labels, grading, readonly feedback and malformed metadata rejection.');
