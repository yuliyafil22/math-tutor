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
(async () => {
  context.request=async()=>({success:true,score:80});
  run("familyRequest=request;currentStudent={id:'child-a'};currentTopic={id:900001,title:'Контрольная №1',assessment_section:'natural',prerequisite_topic_ids:[102,103]};lessonReady=true;journalReady=true;");
  assert.equal(run('expectedQuestionCount()'),10);
  run('syncLessonControls()');assert.equal(elements.get('start-test-btn').disabled,true);
  run("studentProgress={102:{completed:true,score:100},103:{completed:true,score:80}};syncLessonControls()");
  assert.equal(elements.get('start-test-btn').disabled,false);
  let generated=0;context.generate=async()=>{generated++;return {questions:Array.from({length:10},(_,i)=>({type:'number',task_kind:i>=8?'word_problem':'exercise',text:'Контрольная '+i,correct:'1'}))};};
  run('aiRequest=generate');await run('startTest()');
  assert.equal(generated,1);assert.equal(run('currentTests.length'),10);assert.equal(run('testMode'),true);
  assert.ok(!elements.get('test-area').innerHTML.includes('word-problem-label'));
  assert.ok(elements.get('test-area').innerHTML.includes('9. Задача:'));
  assert.ok(elements.get('test-area').innerHTML.includes('10. Задача:'));
  assert.equal(run("questionDisplayText({task_kind:'word_problem',text:'Задача: Условие'})"),'Задача:\nУсловие');
  const writes=[];context.request=async(url,options)=>{if(options)writes.push({url,body:options.body});return {success:true,score:80};};
  run("userAnswers=currentTests.map((q,i)=>({task_kind:q.task_kind,question:q.text,userAnswer:i<8?'1':'2',correctAnswer:'1',is_correct:i<8}));familyRequest=request");
  await run('showTestResults()');await run('journalQueue');
  assert.ok(writes.some(w=>w.url==='/save-test-history'&&w.body.total_questions===10&&w.body.score===80));
  assert.ok(writes.some(w=>w.url==='/save-test-history'&&w.body.answers[8].task_kind==='word_problem'));
  assert.ok(writes.some(w=>w.url==='/save-progress'&&w.body.topic_id===900001));
  assert.equal(run('studentProgress[102].score'),100,'Lesson progress is not overwritten');
  assert.equal(run('studentProgress[900001].score'),80);
  assert.equal(run("topicStatus(currentTopic).line1"),'Контрольная пройдена');
  assert.equal(run("questionDisplayText({task_kind:'word_problem',text:'В клубе было 12 наборов. Для выставки взяли 5. Сколько наборов осталось?'})"),'Задача:\nВ клубе было 12 наборов. Для выставки взяли 5.\n\nСколько наборов осталось?');
  assert.equal(run("questionDisplayText({task_kind:'word_problem',text:'На табло показано 235. Какое число получится после замены десятков нулём?'})"),'Задача:\nНа табло показано 235.\n\nКакое число получится после замены десятков нулём?');
  assert.equal(run("questionDisplayText({task_kind:'exercise',text:'Вычисли: 2 + 3.'})"),'Вычисли: 2 + 3.');
  // A ten-answer draft must restore under the same child/checkpoint.
  context.request=async url=>({entries:url.startsWith('/test-history')?[]:[{id:'draft-check',kind:'test',created_at:'2026-11-30',payload:{state:'draft',questions:Array.from({length:10},(_,i)=>({type:'number',text:'Draft '+i,correct:'1'})),answers:['1','','','','','','','','','']}}]});
  run('familyRequest=request');await run('loadJournal(currentTopic,studentEpoch)');
  assert.equal(run('currentTests.length'),10);assert.equal(elements.get('answer-0').value,'1');
  // Switching the child clears access and cannot borrow another child's marks.
  run("currentStudent={id:'child-b'};studentProgress={}");assert.equal(run('assessmentReady()'),false);
  console.log('Assessment UI passed: locked/open state, ten questions, 8/10 grading, separate progress, draft restore and child isolation.');
})().catch(error=>{console.error(error);process.exitCode=1;});
