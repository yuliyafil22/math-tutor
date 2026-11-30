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
    classList: {add() {}, remove() {}},
    appendChild(child) {this.children.push(child); return child;},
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
const response = (data, status = 200) => ({ok: status < 400, status, json: async () => data});
const a = {id: 'child-a', display_name: 'Александр', avatar: 'panda', grade: 5};
const b = {id: 'child-b', display_name: 'Александр', avatar: 'fox', grade: 3};
context.a = a; context.b = b;

(async () => {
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
  run("selectMaterialGrade('1')");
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
