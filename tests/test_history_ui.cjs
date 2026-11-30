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
  const writes=[];
  context.request = async (url, options) => {
    if (options) {writes.push(options.body); return {success:true};}
    if (url.startsWith('/test-history')) return {entries:[]};
    return {entries:[{id:'e1',kind:'explanation',payload:{text:'Сохранённое объяснение'},created_at:'2026-11-30T00:00:00Z'}]};
  };
  run("familyRequest=request; currentStudent={id:'child-a'}; currentTopic={id:102,title:'Числа'}; journalReady=true");
  run("journalSave('explanation',{text:'Первое объяснение'})");
  run("currentStudent={id:'child-b'}; currentTopic={id:103}");
  await run('journalQueue');
  assert.equal(writes[0].student_id,'child-a');
  assert.equal(writes[0].topic_id,102);
  const restored=await run('loadJournal(currentTopic,studentEpoch)');
  assert.equal(restored,true);
  assert.equal(run('currentExplanation'),'Сохранённое объяснение');
  assert.equal(writes.length,1); // Restoring never writes duplicates.
  context.request=async url => ({entries:url.startsWith('/test-history') ? [] : [{id:'draft-1',kind:'test',created_at:'2026-11-30',payload:{state:'draft',difficulty:'hard',questions:Array.from({length:5},()=>({text:'2 + 2?',correct:'4'})),answers:['4','','','','']}}]});
  run('familyRequest=request');
  await run('loadJournal(currentTopic,studentEpoch)');
  assert.equal(run('testMode'),true);
  assert.equal(run('currentDifficulty'),'hard');
  assert.equal(elements.get('answer-0').value,'4');
  assert.equal(elements.get('test-panel').parentElement,elements.get('chat-messages'));
  assert.match(elements.get('test-area').innerHTML,/2 \+ 2/);
  context.request=async (url,options) => {if(options) {writes.push(options.body);return {success:true};}return {entries:[]};};
  elements.get('answer-0').value='5';
  run('familyRequest=request; journalDraft()');
  await run('journalQueue');
  assert.equal(writes.at(-1).id,'draft-1');
  assert.equal(writes.at(-1).payload.answers[0],'5');
  // A -> B -> A: B must not inherit A's test, ID or selected answer.
  let draftA=JSON.parse(JSON.stringify(writes.at(-1)));
  context.request=async (url,options) => {
    if(options) {
      writes.push(options.body);
      if(options.body.topic_id===103 && options.body.kind==='test') draftA={...draftA,payload:options.body.payload};
      return {success:true};
    }
    if(url.startsWith('/test-history')) return {entries:[]};
    return {entries:url.includes('topic_id=103&') ? [{id:draftA.id,kind:'test',payload:draftA.payload,created_at:'2026-11-30'}] : []};
  };
  context.fetch=async (url,options) => ({ok:true,json:async()=>url.endsWith('/exercises') ? [] : url.endsWith('/generate-tests')
    ? {questions:Array.from({length:5},()=>({text:'Вопрос темы B',correct:'9'}))}
    : {explanation:'Объяснение темы'}});
  run('familyRequest=request');
  await run("selectTopic({id:104,title:'Тема B'})");
  assert.equal(run('testMode'),false);
  assert.equal(run('activeTestEntry'),null);
  assert.equal(run('currentTests.length'),0);
  assert.equal(elements.get('test-panel').style.display,'none');
  const beforeEmptyTest=writes.length;
  await run('startTest()');
  await run('journalQueue');
  assert.equal(writes.length,beforeEmptyTest); // Generating zero-answer tests does not create DB drafts.
  assert.equal(run('currentTests[0].text'),'Вопрос темы B');
  assert.equal(run('activeTestScope.topic_id'),104);
  assert.match(elements.get('test-area').innerHTML,/Тема B/);
  // The DOM stub does not parse innerHTML into fresh inputs; emulate their blank values.
  for(let i=0;i<5;i++) elements.get(`answer-${i}`).value='';
  let emptyNavigationPrompts=0;
  context.window.confirm=()=>{emptyNavigationPrompts++;return true;};
  await run("selectTopic({id:103,title:'Тема A'})");
  assert.equal(emptyNavigationPrompts,0);
  assert.equal(run('currentTests[0].text'),'2 + 2?');
  assert.equal(run('activeTestScope.topic_id'),103);
  assert.equal(elements.get('answer-0').value,'5');
  assert.equal(elements.get('start-test-btn').textContent,'▶ Продолжить тест');
  const questionMarkup=elements.get('test-area').innerHTML;
  await run('startTest()');
  assert.equal(elements.get('test-area').innerHTML,questionMarkup); // Continue does not rebuild and lose answers.
  context.window.confirm=()=>false;
  await run("selectTopic({id:104,title:'Тема B'})");
  assert.equal(run('currentTopic.id'),103);
  assert.equal(elements.get('answer-0').value,'5');
  context.window.confirm=()=>{emptyNavigationPrompts++;return true;};
  // Erasing all answers invalidates the saved draft; zero is still a real answer.
  for(let i=0;i<5;i++) elements.get(`answer-${i}`).value='';
  elements.get('answer-0').value='0';
  assert.equal(run('testHasAnswers()'),true);
  elements.get('answer-0').value='';
  run('journalDraft()'); await run('journalQueue');
  assert.equal(writes.at(-1).payload.state,'cancelled');
  await run("selectTopic({id:104,title:'Тема B'})");
  await run("selectTopic({id:103,title:'Тема A'})");
  assert.equal(emptyNavigationPrompts,0);
  assert.equal(run('testMode'),false);
  assert.equal(run('activeTestEntry'),null);
  // Empty drafts saved by the previous version must not reappear.
  context.request=async url=>({entries:url.startsWith('/test-history') ? [] : [{id:'old-empty',kind:'test',created_at:'2026-11-30',payload:{state:'draft',questions:Array.from({length:5},()=>({text:'Old',correct:'1'})),answers:[]}}]});
  run('familyRequest=request');
  await run('loadJournal(currentTopic,studentEpoch)');
  assert.equal(run('testMode'),false);
  assert.equal(run('activeTestEntry'),null);
  context.request=async () => {throw new Error('Offline');};
  run("familyRequest=request; journalSave('question',{text:'Вопрос'})");
  await run('journalQueue');
  assert.equal(run('journalFailed.size'),1);
  assert.equal(run('journalPending'),0);
  context.request=async (url,options) => options ? {success:true} : {entries:[]};
  run('familyRequest=request');
  await run('loadJournal(currentTopic,studentEpoch)');
  assert.equal(run('journalFailed.size'),0);
  context.request=() => new Promise(resolve => {context.resolveHistory=resolve;});
  run('familyRequest=request');
  const pending=run('loadJournal(currentTopic,studentEpoch)');
  await new Promise(resolve => setImmediate(resolve));
  run('studentEpoch++; currentExplanation="Другая тема"');
  context.resolveHistory({entries:[]});
  await pending;
  assert.equal(run('currentExplanation'),'Другая тема');
  console.log('Journal checks passed: captured child/topic, restore without duplicates, retry, stale response isolation.');
})().catch(error => {console.error(error);process.exitCode=1;});
