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
// Both controls share one utterance; cancellation events must not reset a newer one.
context.SpeechSynthesisUtterance = function(text) {this.text = text;};
const spoken = [];
let pauses = 0, resumes = 0;
Object.assign(context.window.speechSynthesis, {
  getVoices() {return [{name:'Test Russian',lang:'ru-RU'}];},
  speak(u) {spoken.push(u);}, pause() {pauses++;}, resume() {resumes++;},
});
const lower = element(), lowerStop = element();
context.lower = lower; context.lowerStop = lowerStop;
run("currentExplanation='Проверка темы'; topicSpeechControls.add({button:lower,stop:lowerStop}); updateSpeechButton()");
assert.equal(lower.textContent, '🔊 Озвучить тему');
run('toggleSpeech()');
assert.equal(lower.textContent, '⏸ Пауза');
assert.equal(elements.get('speech-toggle-btn').textContent, lower.textContent);
assert.equal(lowerStop.hidden, false);
run('toggleSpeech()');
assert.equal(lower.textContent, '▶ Продолжить');
run('toggleSpeech()');
assert.equal(spoken.length, 1); // Resume uses the same utterance, not a restart.
assert.equal(pauses, 1); assert.equal(resumes, 1);
const oldSpeech = spoken[0];
run('stopSpeech(); toggleSpeech()');
oldSpeech.onend();
assert.equal(lower.textContent, '⏸ Пауза');
spoken[1].onend();
assert.equal(lower.textContent, '🔊 Озвучить тему');
run('toggleSpeech(); toggleSpeech(); clearChat()');
assert.equal(run('speechState'), 'idle');
assert.equal(run('currentUtterance'), null);
assert.equal(run('topicSpeechControls.size'), 0);
run("currentExplanation=''");
const response = (data, status = 200) => ({ok: status < 400, status, json: async () => data});
const a = {id: 'child-a', display_name: 'Александр', avatar: 'panda', grade: 5};
const b = {id: 'child-b', display_name: 'Александр', avatar: 'fox', grade: 3};
context.a = a; context.b = b;

(async () => {
  run("currentStudent={id:'variant-a'};rememberTestQuestions(101,[{text:'Сравни 47 и 74'}])");
  assert.equal(run('getRecentTestQuestions(101)[0]'),'Сравни 47 и 74');
  assert.equal(run('getRecentTestQuestions(102).length'),0);
  run("currentStudent={id:'variant-b'}");
  assert.equal(run('getRecentTestQuestions(101).length'),0);
  storage.clear();run('currentStudent=null');
  assert.equal(run("isAnswerCorrect({options:['12, 34, 56','12, 56, 34','34, 12, 56','56, 34, 12'],correct:'12, 34, 56',correct_format:'value'},'12, 56, 34')"),false);
  assert.equal(run("isAnswerCorrect({options:['B','C','A','D'],correct:'A',correct_format:'value'},'A')"),true);
  assert.equal(run("isAnswerCorrect({correct:'2.5'},'2,5')"),true);
  run("topics=[{id:101,class_num:5,title:'Пройденная тема',order_num:1},{id:102,class_num:5,title:'Текущая тема',order_num:2}]; studentProgress={101:{completed:true,score:100}};topicStates={102:{started:true,best_score:60}};currentTopic=topics[1];renderTopics()");
  let topicButtons=elements.get('topics-list').children.filter(e=>e.className?.includes('topic-item')).slice(-2);
  assert.match(topicButtons[0].className,/completed/);
  assert.ok(!topicButtons[0].className.includes('is-current'));
  assert.match(topicButtons[1].className,/is-current/);
  assert.match(topicButtons[1].innerHTML,/Сейчас изучаем/);
  assert.equal(topicButtons[1].type,'button');
  run('currentTopic=topics[0];renderTopics()');
  topicButtons=elements.get('topics-list').children.filter(e=>e.className?.includes('topic-item')).slice(-2);
  assert.match(topicButtons[0].className,/completed is-current/);
  assert.ok(!topicButtons[0].innerHTML.includes('Сейчас изучаем'));
  assert.match(topicButtons[0].innerHTML,/Тема освоена/);
  assert.match(topicButtons[0].innerHTML,/Лучший результат: 100%/);
  assert.match(topicButtons[1].innerHTML,/Начали изучать/);
  assert.match(topicButtons[1].innerHTML,/Результат теста: 60%. Нужно 80%/);
  assert.equal((topicButtons[1].innerHTML.match(/topic-status-line/g)||[]).length,2);
  assert.ok(!topicButtons[1].className.includes('is-current'));
  run('topics=[];studentProgress={};topicStates={};currentTopic=null');
  run("currentStudent={id:'states-child'};currentTopic={id:7};topicStates={}");
  assert.equal(run('topicStatus(currentTopic).line1'),'');
  run("recordTopicState('other-child',7,'explanation',{text:'Not mine'})");
  assert.equal(run('topicStatus(currentTopic).line1'),'');
  run("recordTopicState('states-child',7,'explanation',{text:'Loaded'})");
  assert.equal(run('topicStatus(currentTopic).line1'),'Сейчас изучаем');
  run("recordTopicState('states-child',7,'test',{state:'completed',score:0})");
  assert.equal(run('topicStatus(currentTopic).line2'),'Результат теста: 0%. Нужно 80%');
  run("recordTopicState('states-child',7,'test',{state:'completed',score:60});recordTopicState('states-child',7,'test',{state:'completed',score:40});currentTopic=null");
  assert.equal(run('topicStatus({id:7}).line1'),'Начали изучать');
  assert.equal(run('topicStatus({id:7}).line2'),'Результат теста: 60%. Нужно 80%');
  run('currentStudent=null;topicStates={}');
  const lesson = run('renderAssistantMarkdown("### Цифра и число\\nТекст\\n\\n1. **Значение цифры:**\\nТекст\\n\\n### Пример\\n325 = 300 + 20 + 5\\n\\n### Итог\\nЗапомни правило.")');
  assert.match(lesson,/<h3>Значение цифры<\/h3>/);
  assert.ok(!lesson.includes('<ol>'));
  assert.match(lesson,/<section class="lesson-example">/);
  assert.match(lesson,/<section class="lesson-remember"><h3>Главное запомнить/);
  const exampleBox = element(); exampleBox.textContent = '408 = 400 + 0 + 8';
  context.lessonContent = {querySelector: () => exampleBox};
  run("currentTopic={title:'Запись натуральных чисел'}; enhancePlaceValueExample(lessonContent)");
  const interactive = exampleBox.children[1];
  assert.equal(interactive.children[2].textContent,'408 = 400 + 0 + 8');
  interactive.children[0].onclick();
  assert.equal(interactive.children[2].textContent,'760 = 700 + 60 + 0');
  assert.equal(interactive.children[3].children[1].children.length,3);
  run('currentTopic=null');
  const options = run("renderResultOptions({options:['1','2','3','<img src=x>'],correct:'B'},'3')");
  assert.equal((options.match(/class="result-option[ "]/g) || []).length,4);
  assert.match(options,/B\. 2/);
  assert.match(options,/C\. 3/);
  assert.equal((options.match(/Твой выбор/g) || []).length,1);
  assert.equal((options.match(/Правильный ответ/g) || []).length,1);
  assert.ok(!options.includes('<img'));
  assert.equal(run("renderResultOptions({type:'number',correct:'1'},'1')"),'');
  const notice = run("addMessage('system','Сохраняем результат…')");
  assert.equal(notice.children.length,0);
  run("setFamilySession({access_token:'test-access',refresh_token:'test-refresh'})");
  context.fetch = async () => response({success:true,score:80});
  for (const correct of [3,4,5]) {
    run('resetStudent(); currentStudent=a; currentTopic={id:102}; currentExplanation="Объяснение"');
    run(`currentTests=Array.from({length:5},(_,i)=>({type:'number',text:'Вопрос '+i,correct:'1'})); userAnswers=currentTests.map((q,i)=>({question:q.text,userAnswer:'1',correctAnswer:'1',is_correct:i<${correct}}))`);
    await run('showTestResults()');
    const resultStatus = elements.get('chat-messages').children.at(-1).children[0];
    assert.match(resultStatus.textContent, new RegExp(`${correct} из 5`));
    assert.equal(resultStatus.children.length,1); // Action group, no speech button.
    assert.equal(resultStatus.children[0].children.length,2);
    assert.equal(resultStatus.children[0].children[0].textContent,'Объяснить иначе');
    assert.equal(resultStatus.children[0].children[1].textContent,'Пройти новый тест');
    assert.equal(run('Boolean(studentProgress[102]?.completed)'),correct>=4);
    if (correct===3) assert.match(resultStatus.textContent,/80%/);
  }
  run('resetStudent()');
  const pressed = {};
  const buttons = ['medium','hard'].map(level => ({
    disabled:false, getAttribute: () => level,
    setAttribute: (name,value) => {pressed[level] = value;},
    classList: {toggle: (name,value) => {pressed[level + 'Active'] = value;}},
  }));
  context.document.querySelectorAll = selector => selector === '.difficulty-btn' ? buttons : [];
  run('syncDifficultyButtons()');
  assert.equal(pressed.medium,'true');
  assert.equal(pressed.hard,'false');
  run("setDifficulty('hard')");
  assert.equal(run('currentDifficulty'),'hard');
  assert.equal(pressed.hardActive,true);
  run('testMode=true');
  run("setDifficulty('medium')");
  assert.equal(run('currentDifficulty'),'hard');
  run('resetStudent()');
  assert.equal(run('currentDifficulty'),'medium');
  assert.equal(pressed.mediumActive,true);
  const formatted = run('renderAssistantMarkdown("### Заголовок\\n\\n**Важно**\\n\\n1. Первый\\n2. Второй\\n\\n- Пример\\n<img src=x onerror=alert(1)>")');
  assert.match(formatted, /<h3>Заголовок<\/h3>/);
  assert.match(formatted, /<strong>Важно<\/strong>/);
  assert.match(formatted, /<ol><li>Первый<\/li><li>Второй<\/li><\/ol>/);
  assert.match(formatted, /<ul><li>Пример<\/li><\/ul>/);
  assert.ok(!formatted.includes('<img'));
  assert.match(formatted, /&lt;img/);
  // First topic selection never warns about a nonexistent test.
  let confirmations = 0;
  context.window.confirm = () => {confirmations++; return false;};
  context.fetch = async url => url.endsWith('/exercises') ? response([]) : response({explanation:'Объяснение'});
  run('currentStudent=a');
  let releaseTopic;
  context.fetch = async url => url.endsWith('/exercises') ? response([]) : new Promise(resolve => {releaseTopic=()=>resolve(response({explanation:'Объяснение'}));});
  const openingTopic = run("selectTopic({id:102,title:'Числа'})");
  assert.equal(run('isOpeningTopic'),true);
  for (const id of ['speech-toggle-btn','reexplain-btn','start-test-btn','voice-input-btn','send-question-btn','question-input']) {
    assert.equal(elements.get(id).disabled,true,`${id} must be disabled while opening`);
  }
  await new Promise(resolve => setImmediate(resolve));
  releaseTopic();
  await openingTopic;
  assert.equal(run('isOpeningTopic'),false);
  assert.equal(elements.get('start-test-btn').disabled,false);
  assert.equal(elements.get('question-input').disabled,false);
  assert.equal(elements.get('chat-messages').scrollTop,0);
  assert.equal(confirmations,0);
  assert.equal(run('currentTopic.id'),102);
  context.fetch=async url => url.endsWith('/exercises') ? response([]) : response({detail:'Unavailable'},503);
  await run("selectTopic({id:102,title:'Числа'})");
  assert.equal(run('lessonReady'),false);
  assert.equal(elements.get('start-test-btn').disabled,true);
  assert.equal(elements.get('voice-input-btn').disabled,true);
  context.fetch=async url => url.endsWith('/exercises') ? response([]) : response({detail:'Суточная квота: новые запросы после 00:00'},429);
  await run("selectTopic({id:102,title:'Числа'})");
  const quotaMessage=elements.get('chat-messages').children.find(row=>row.children?.[0]?.textContent?.includes('после 00:00'));
  assert.ok(quotaMessage,'Daily quota error must be visible instead of generic loading failure');
  context.fetch=async url => url.endsWith('/exercises') ? response([]) : response({explanation:'Объяснение'});
  await run("selectTopic({id:102,title:'Числа'})");
  assert.equal(run('lessonReady'),true);
  assert.equal(elements.get('start-test-btn').disabled,false);
  const explanations = [];
  context.fetch = async (url, options) => {
    explanations.push(JSON.parse(options.body));
    return response({explanation:'Новый пример ' + explanations.length});
  };
  await run('repeatExplanation()');
  assert.equal(explanations[0].reexplain,true);
  assert.equal(explanations[0].previous_explanation,'Объяснение');
  assert.equal(run('currentExplanation'),'Новый пример 1');
  await run('repeatExplanation()');
  assert.equal(explanations[1].previous_explanation,'Новый пример 1');
  context.fetch = async () => response({detail:'Unavailable'},503);
  await run('repeatExplanation()');
  assert.equal(run('currentExplanation'),'Новый пример 2');
  assert.equal(run('isReexplaining'),false);
  let releaseExplanation;
  context.fetch = () => new Promise(resolve => {releaseExplanation = () => resolve(response({explanation:'Late answer'}));});
  const pendingExplanation = run('repeatExplanation()');
  await run('repeatExplanation()'); // A second click must not send another request.
  run('studentEpoch++; currentExplanation="Другая тема"; isReexplaining=false');
  releaseExplanation(); await pendingExplanation;
  assert.equal(run('currentExplanation'),'Другая тема');
  // Cancelling navigation preserves the current test and performs no requests.
  run("testMode=true; currentTests=[{text:'Задание'}]; userAnswers=[{userAnswer:'1'}]");
  const epochBefore = run('studentEpoch');
  context.fetch = async () => {throw new Error('Cancelled navigation must not fetch');};
  await run("selectTopic({id:103,title:'Луч'})");
  assert.equal(confirmations,1);
  assert.equal(run('currentTopic.id'),102);
  assert.equal(run('currentTests.length'),1);
  assert.equal(run('userAnswers.length'),1);
  assert.equal(run('studentEpoch'),epochBefore);
  context.window.confirm = () => true;
  context.fetch = async url => url.endsWith('/exercises') ? response([]) : response({explanation:'Другая тема'});
  await run("selectTopic({id:103,title:'Луч'})");
  assert.equal(run('currentTopic.id'),103);
  assert.equal(run('testMode'),false);
  assert.equal(run('currentTests.length'),0);
  // Closing during generation invalidates its response; saving cannot be closed.
  run('isGeneratingTest=true');
  const generationEpoch = run('studentEpoch');
  assert.equal(run('closeTestPanel()'),true);
  assert.ok(run('studentEpoch') > generationEpoch);
  run('isSavingResult=true');
  assert.equal(run('closeTestPanel()'),false);
  run('resetStudent()');
  run("setFamilySession({access_token:'test-access',refresh_token:'test-refresh'})");
  const requests = [];
  context.fetch = async (url, options) => {
    requests.push({url, options});
    if (url.includes('/get-progress?student_id=child-a')) return response({progress: {'102': {score:100,completed:true}}});
    if (url.includes('/get-progress?student_id=child-b')) return response({progress: {}});
    if (url.endsWith('/topics')) return response([{id:102,class_num:5,title:'Числа',order_num:1},{id:1,class_num:1,title:'Другая тема',order_num:1},{id:30,class_num:3,title:'Третьекласснику',order_num:1}]);
    if (url.endsWith('/save-progress')) return response({success:false});
    if (url.endsWith('/auth/logout')) return response({success:true});
    throw new Error('Unexpected request');
  };
  await run('selectChild(a)');
  assert.equal(run('currentStudent.id'), 'child-a');
  assert.equal(run('studentProgress[102].score'),100);
  assert.equal(run('topics.length'),1);
  assert.equal(run('materialGrade'),5);
  run('topicStates={102:{started:true,best_score:60,draft:false}}');
  run("selectMaterialGrade('1')");
  assert.equal(run('topicStates[102].best_score'),60);
  assert.equal(run('topics[0].id'),1);
  assert.equal(run('studentProgress[102].score'),100);
  assert.equal(run('currentStudent.id'),'child-a');
  assert.equal(run('currentStudent.grade'),5);
  assert.equal(run('topics.filter(t => studentProgress[t.id]?.completed).length'),0);
  run("selectMaterialGrade('5')");
  assert.equal(run('topics[0].id'),102);
  assert.equal(run('studentProgress[102].score'),100);
  run('testMode=true');
  context.window.confirm = () => false;
  run("selectMaterialGrade('1')");
  assert.equal(run('materialGrade'),5);
  context.window.confirm = () => true;
  run("selectMaterialGrade('1')");
  assert.equal(run('testMode'),false);
  assert.match(elements.get('user-name-display').textContent, /Александр/);
  await run('selectChild(b)');
  assert.equal(run('currentStudent.id'), 'child-b');
  assert.equal(run('materialGrade'),3);
  assert.equal(run('topics[0].id'),30);
  assert.equal(elements.get('material-grade').value,'3');
  assert.equal(run('Object.keys(studentProgress).length'),0);
  assert.equal(run('currentTopic'),null);
  assert.equal(run('currentTests.length'),0);
  assert.match(elements.get('user-name-display').textContent, /🦊/);
  assert.ok(requests.every(r => !r.url.includes('student_name')));
  assert.ok(requests.filter(r => r.url.includes('/get-progress')).every(r => r.options.headers.Authorization === 'Bearer test-access'));

  await assert.rejects(run('saveProgressToDB(102,100,currentStudent,studentEpoch)'));
  assert.equal(run('studentProgress[102]'), undefined);

  // A delayed response from A must not populate B's profile.
  let release;
  context.fetch = url => url.includes('child-a')
    ? new Promise(resolve => {release = () => resolve(response({progress:{'102':{completed:true,score:100}}}));})
    : Promise.resolve(response({progress:{}}));
  run('currentStudent=a');
  const pending = run('loadStudentProgress()');
  run('resetStudent(); currentStudent=b');
  release(); await pending;
  assert.equal(run('Object.keys(studentProgress).length'),0);

  // Simultaneous expired requests share one refresh call.
  let refreshCount = 0;
  context.fetch = async (url, options) => {
    if (url.endsWith('/auth/refresh')) {refreshCount++; return response({access_token:'new-access',refresh_token:'new-refresh'});}
    return options.headers.Authorization === 'Bearer new-access' ? response({profiles:[]}) : response({},401);
  };
  await run("Promise.all([familyRequest('/profiles'),familyRequest('/profiles')])");
  assert.equal(refreshCount,1);

  // AI transport supplies the selected child and authenticated session.
  run("currentStudent={id:'child-ai'}");
  context.fetch=async(url,options)=>{
    assert.equal(options.headers.Authorization,'Bearer new-access');
    assert.equal(JSON.parse(options.body).student_id,'child-ai');
    return response({answer:'Ответ'});
  };
  assert.equal((await run("aiRequest('/chat',{topic_id:102,question:'Почему?'})")).answer,'Ответ');
  context.fetch=()=>new Promise(resolve=>{release=()=>resolve(response({answer:'Late'}));});
  const pendingAi=run("aiRequest('/chat',{topic_id:102,question:'Почему?'})");
  run('studentEpoch++');release();
  await assert.rejects(pendingAi,/Занятие изменилось/);

  // Untrusted chat content is text, not an executable HTML fragment.
  run("addMessage('user','<img src=x onerror=alert(1)>')");
  const message = elements.get('chat-messages').children.at(-1).children[0];
  assert.equal(message.textContent,'<img src=x onerror=alert(1)>');
  assert.equal(message.innerHTML,'');

  context.fetch = async () => response({success:true});
  await run('logout()');
  assert.equal(run('familySession'),null);
  assert.equal(run('currentStudent'),null);
  assert.equal(storage.size,0);
  console.log('UI checks passed: default profile grade, unrestricted class switching, progress preservation, unfinished-test confirmation, profile isolation, checked saves, stale responses, shared refresh, text safety, logout.');
})().catch(error => {console.error(error); process.exitCode = 1;});
