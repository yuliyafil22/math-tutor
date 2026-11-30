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
// This suite isolates journal behavior; authenticated transport is tested separately.
run(`aiRequest=async(path,payload)=>{const response=await fetch(API_URL+path,{method:'POST',body:JSON.stringify(payload)});const data=await response.json();if(!response.ok)throw new Error(data.detail||'Unavailable');return data;}`);
context.crypto = {randomUUID: () => '30000000-0000-0000-0000-000000000001'};
vm.runInContext(fs.readFileSync(path.join(base,'frontend/history.js'),'utf8'),context);
vm.runInContext(fs.readFileSync(path.join(base,'frontend/exercise-history.js'),'utf8'),context);
(async()=>{
 let calls=0,release;
 context.fetch=()=>{calls++;return new Promise(resolve=>{release=resolve;});};
 run("currentStudent={id:'a'};currentTopic={id:102,title:'Числа'};lessonReady=true;journalReady=true;familyRequest=async()=>({success:true})");
 const first=run("openExercise({id:10,exercise_number:'10'})");
 await run("openExercise({id:10,exercise_number:'10'})");assert.equal(calls,1);
 release({ok:true,json:async()=>({answer:'Разбор задачи 10',kind:'exercise'})});await first;
 await run("openExercise({id:10,exercise_number:'10'})");assert.equal(calls,1);
 assert.equal(run("exerciseSolutions.get(exerciseKey('10')).pending"),false);
 run("currentTopic={id:103,title:'Другая тема'}");
 const second=run("openExercise({id:20,exercise_number:'10'})");assert.equal(calls,2);
 release({ok:false,json:async()=>({detail:'Unavailable'})});await second;
 assert.equal(run("exerciseSolutions.has(exerciseKey('10'))"),false);
 const retry=run("openExercise({id:20,exercise_number:'10'})");assert.equal(calls,3);
 run("studentEpoch++;currentStudent={id:'b'};clearExerciseHistory()");
 release({ok:true,json:async()=>({answer:'Late answer'})});await retry;
 assert.equal(run('exerciseSolutions.size'),0);
 context.request=async url=>({entries:url.startsWith('/test-history')?[]:[
  {id:'q1',kind:'question',created_at:'2026-11-30T10:00:00Z',payload:{text:'Помоги решить №10',exercise_number:'10'}},
  {id:'a1',kind:'answer',created_at:'2026-11-30T10:00:01Z',payload:{text:'Сохранённый разбор',exercise_number:'10',exercise_id:20}}
 ]});run('familyRequest=request');await run('loadJournal(currentTopic,studentEpoch)');run('lessonReady=true');
 assert.equal(run('exerciseSolutions.size'),1);
 const before=calls;await run("openExercise({id:20,exercise_number:'10'})");assert.equal(calls,before);
 run('clearExerciseHistory()');
 context.request=async url=>({entries:url.startsWith('/test-history')?[]:[
  {id:'q1',kind:'question',created_at:'2026-11-30T10:00:00Z',payload:{text:'Помоги решить №10'}},
  {id:'a1',kind:'answer',created_at:'2026-11-30T10:00:01Z',payload:{text:'Первый разбор'}},
  {id:'q2',kind:'question',created_at:'2026-11-30T10:00:02Z',payload:{text:'Помоги решить №10'}},
  {id:'a2',kind:'answer',created_at:'2026-11-30T10:00:03Z',payload:{text:'Повторный разбор'}}
 ]});run('familyRequest=request');await run('loadJournal(currentTopic,studentEpoch)');
 assert.equal(run('exerciseSolutions.size'),1);
 assert.equal(run("exactExerciseQuestion('Объясни ещё раз шаг 10')"),null);
 console.log('Exercise checks passed: pending/repeated clicks, scoped reuse, retry, late responses, saved and legacy history.');
})().catch(error=>{console.error(error);process.exitCode=1;});
