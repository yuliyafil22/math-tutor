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

const shopping='Анна купила 3 книги по 150 рублей каждая и 2 тетради по 50 рублей. Сколько всего рублей она потратила?';
context.shopping=shopping;
run("purchase={type:'number',task_kind:'word_problem',text:shopping,correct:'600'}");
assert.equal(run("legacyPurchaseKey(purchase)"),'550');
assert.ok(!run('questionDisplayText(purchase)').includes('рублей'));
assert.ok(run('questionDisplayText(purchase)').includes('150 тенге'));
assert.ok(run("questionDisplayText({text:'Цена 1 рубль, 2 рубля и 5 рублей.'})").includes('1 тенге, 2 тенге и 5 тенге'));
assert.equal(run("isAnswerCorrect(purchase,'550')"),true);
assert.equal(run("isAnswerCorrect(purchase,'600')"),false);
assert.equal(run("legacyPurchaseKey({...purchase,text:shopping+' Доставка стоит 50 рублей.'})"),null,'Unknown conditions must not be guessed');
assert.equal(run("legacyPurchaseKey({...purchase,options:['500','550','600','650']})"),null,'Do not reinterpret old choice options');
for(const [key,answer,expected] of [['1/2','2/4',true],['1/2','0,5',true],['1/2','.5',true],['1/2','1/3',false],['3/4','6/8',true],['-1/2','-2/4',true],['1/2','1/0',false],['100000000000000000001','100000000000000000002',false]]) {
 context.key=key;context.answer=answer;assert.equal(run("isAnswerCorrect({correct:key},answer)"),expected,`${key} vs ${answer}`);
}
run("submitted=null;showTestResults=()=>{submitted=userAnswers};currentStudent={id:'child-a'};currentTopic={id:102};currentTests=[purchase,...Array.from({length:4},(_,i)=>({type:'number',text:'Вопрос '+i,correct:'1'}))]");
for(let i=0;i<5;i++)elements.get(`answer-${i}`)?.value;
run("document.getElementById('answer-0').value='550';for(let i=1;i<5;i++)document.getElementById('answer-'+i).value='1';submitTestAnswers()");
assert.equal(run('submitted[0].is_correct'),true);assert.equal(run('submitted[0].correctAnswer'),'550');
run("submitted=null;currentTests[0]={type:'number',task_kind:'word_problem',text:'Старое непроверенное условие',correct:'600'};submitTestAnswers()");
assert.equal(run('submitted'),null,'An unverified legacy story must not issue a wrong score');
assert.ok(run("questionDisplayText({task_kind:'word_problem',text:'Турист прошёл часть пути. Какую долю пути он прошёл?'})").includes('\n\nКакую'));
console.log('Answer key UI passed: 550/600 regression, unknown legacy guard, exact equivalent fractions, large integers and safe draft grading.');
