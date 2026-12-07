// Offline TTS capability and state checks. No network, credentials or real speech.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, '../frontend/index.html'), 'utf8');
const inline = html.match(/<script>([\s\S]*?)<\/script>/)[1];
let cases = 0;
function fixture(voices = [], supported = true, storage = new Map()) {
  const elements = new Map(), timers = new Map(), listeners = new Set(), spoken = [];
  let now = 0, timerId = 0;
  function element() {
    return {style:{}, value:'', textContent:'', hidden:false, disabled:false, children:[],
      classList:{add(){},remove(){},toggle(){}}, setAttribute(){},
      appendChild(child){this.children.push(child);child.parentElement=this;return child;},
      replaceChildren(...children){this.children=children;}, querySelectorAll(){return [];},
      querySelector(){return null;}, remove(){}};
  }
  const synth = {voices, pauses:0, resumes:0, cancels:0, silent:false,
    getVoices(){return this.voices;}, cancel(){this.cancels++;},
    speak(u){spoken.push(u); if (!this.silent) u.onstart?.();},
    pause(){this.pauses++;}, resume(){this.resumes++;},
    addEventListener(event,fn){if(event==='voiceschanged')listeners.add(fn);},
    removeEventListener(event,fn){listeners.delete(fn);}};
  const context = vm.createContext({console, JSON, Date, String, Number, Set, Math, Promise,
    window:{speechSynthesis:supported?synth:undefined,location:{href:'https://example.test/tutor'},confirm:()=>true},
    document:{getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);},
      createElement:()=>element(),querySelectorAll:()=>[],querySelector:()=>null},
    assessmentReady:()=>true,
    SpeechSynthesisUtterance:function(text){this.text=text;},
    localStorage:{getItem:key=>storage.get(key)||null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},
    setTimeout(fn,ms){timers.set(++timerId,{fn,at:now+ms});return timerId;},
    clearTimeout(id){timers.delete(id);},
    fetch:async()=>{throw new Error('Unexpected network');}});
  vm.runInContext(inline,context);
  const run = code => vm.runInContext(code,context);
  run("currentStudent={id:'child-a'};currentTopic={id:102};lessonReady=true;currentExplanation='Точки 5 и 15. Расстояние равно 10.'");
  const tick = ms => {
    const end=now+ms;
    for (;;) {
      const next=[...timers].filter(([,t])=>t.at<=end).sort((a,b)=>a[1].at-b[1].at)[0];
      if(!next)break;
      now=next[1].at;timers.delete(next[0]);next[1].fn();
    }
    now=end;
  };
  return {synth,context,run,elements,spoken,timers,listeners,tick,storage,
    changed(){[...listeners].forEach(fn=>fn());},
    message(){return elements.get('speech-support-message')?.textContent||'';}};
}
function test(name,fn){fn();cases++;console.log('PASS',name);}
test('exact Russian is preferred, settings and full text retained',()=>{
  const f=fixture([{lang:'en-US'},{lang:'ru'},{lang:'ru-RU'}]);f.run('toggleSpeech()');
  assert.equal(f.spoken.length,1);assert.equal(f.spoken[0].voice,f.synth.voices[2]);
  assert.match(f.spoken[0].text,/Точки/);assert.equal(f.spoken[0].rate,0.95);assert.equal(f.spoken[0].pitch,1.1);
  assert.equal(f.timers.size,0);
});
test('Russian language variants accepted, other languages rejected',()=>{
  for(const lang of ['RU_ru','ru','ru-KZ',' ru-ru ']){
    const f=fixture([{lang:'en-US'},{lang}]);f.run('toggleSpeech()');assert.equal(f.spoken[0].voice.lang,lang);
    assert.equal(f.spoken[0].lang,lang.trim().replace(/_/g,'-'));
  }
  const f=fixture([{lang:'en-RU'},{lang:'russian'}]);f.run('toggleSpeech()');f.tick(3000);assert.equal(f.spoken.length,0);
});
test('English-only voices never used as fallback',()=>{
  const f=fixture([{lang:'en-US'}]);f.run('toggleSpeech()');assert.equal(f.run('speechState'),'checking');
  assert.equal(f.elements.get('speech-toggle-btn').disabled,true);f.tick(3000);
  assert.equal(f.spoken.length,0);assert.match(f.message(),/Русская озвучка недоступна/);
  assert.match(f.message(),/Chrome/);assert.match(f.message(),/Safari/);
  assert.equal(f.run('speechState'),'idle');assert.equal(f.elements.get('speech-toggle-btn').disabled,false);
  assert.equal(f.timers.size,0);assert.equal(f.listeners.size,0);
});
test('missing synthesis or utterance API gets readable unsupported message',()=>{
  const f=fixture([],false);f.run('toggleSpeech()');assert.match(f.message(),/не поддерживает/);assert.equal(f.spoken.length,0);
  const g=fixture([{lang:'ru-RU'}]);g.run('SpeechSynthesisUtterance=undefined;toggleSpeech()');assert.match(g.message(),/не поддерживает/);
});
test('delayed voices event enables explicit gesture retry, without autoplay',()=>{
  const f=fixture();f.run('toggleSpeech()');f.synth.voices=[{lang:'ru-RU'}];f.changed();
  assert.match(f.message(),/Русский голос найден/);assert.equal(f.spoken.length,0);
  assert.equal(f.timers.size,0);assert.equal(f.listeners.size,0);
  f.run('retrySpeech()');assert.equal(f.spoken.length,1);assert.equal(f.run('speechState'),'playing');
  assert.equal(f.elements.get('speech-support-notice').hidden,true);
});
test('polling also discovers voices without voiceschanged',()=>{
  const f=fixture();f.synth.addEventListener=undefined;f.synth.removeEventListener=undefined;
  f.run('toggleSpeech()');f.synth.voices=[{lang:'ru_RU'}];f.tick(150);
  assert.match(f.message(),/Русский голос найден/);assert.equal(f.timers.size,0);
});
test('retry after timeout can start a newly installed Russian voice',()=>{
  const f=fixture();f.run('toggleSpeech()');f.tick(3000);f.synth.voices=[{lang:'ru-RU'}];f.run('retrySpeech()');
  assert.equal(f.spoken.length,1);
});
test('repeated start during checking does not create parallel waits',()=>{
  const f=fixture();f.run('toggleSpeech();toggleSpeech()');assert.equal(f.listeners.size,1);assert.equal(f.timers.size,2);
  f.run('stopSpeech()');assert.equal(f.timers.size,0);assert.equal(f.listeners.size,0);
});
test('late voice events after topic or child change cannot restart old text',()=>{
  const f=fixture();f.run('toggleSpeech()');const callback=[...f.listeners][0];
  f.run("stopSpeech();studentEpoch++;currentStudent={id:'child-b'};currentTopic={id:103};currentExplanation='Новая тема'");
  f.synth.voices=[{lang:'ru-RU'}];callback();f.tick(4000);
  assert.equal(f.spoken.length,0);assert.equal(f.run('speechState'),'idle');assert.equal(f.elements.get('speech-support-notice').hidden,true);
});
test('throwing voice enumeration fails closed',()=>{
  const f=fixture();f.synth.getVoices=()=>{throw new Error('Unavailable');};f.run('toggleSpeech()');f.tick(3000);
  assert.equal(f.spoken.length,0);assert.match(f.message(),/недоступна/);
});
test('pause, resume, stop and late events remain synchronized',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.run('toggleSpeech();toggleSpeech();toggleSpeech()');
  assert.equal(f.spoken.length,1);assert.equal(f.synth.pauses,1);assert.equal(f.synth.resumes,1);
  const old=f.spoken[0];f.run('stopSpeech();toggleSpeech()');old.onend();old.onerror({error:'failed'});
  assert.equal(f.run('speechState'),'playing');assert.equal(f.elements.get('speech-support-notice').hidden,true);
  while(f.run('speechState')==='playing') f.spoken.at(-1).onend();
  assert.equal(f.run('speechState'),'idle');
});

test('formatting is not multiplication and prose dashes are not minus',()=>{
  const f=fixture();
  const text=f.run(`textToSpeechFormat('### Способы\\n1. **Сравнение по величине:**\\n- Число — это количество.\\n2. **По разрядам:**')`);
  assert.doesNotMatch(text,/умножить|минус|[*#]/);
  assert.match(text,/Сравнение по величине\./);assert.match(text,/По разрядам\./);
});

test('headings are spoken separately with a cancellable pause',()=>{
  const f=fixture([{lang:'ru-RU'}]);
  f.run("currentExplanation='### Главная мысль\\nЧисла нужны для счёта.\\n**Цифры и числа:**\\nЦифр десять.';toggleSpeech()");
  assert.equal(f.spoken[0].text,'Главная мысль.');f.spoken[0].onend();
  f.tick(449);assert.equal(f.spoken.length,1);f.tick(1);
  assert.equal(f.spoken[1].text,'Числа нужны для счёта.');f.spoken[1].onend();
  assert.equal(f.spoken[2].text,'Цифры и числа.');f.spoken[2].onend();
  f.run('toggleSpeech()');f.tick(1000);assert.equal(f.spoken.length,3);
  assert.equal(f.run('speechState'),'paused');f.run('toggleSpeech()');
  assert.equal(f.spoken[3].text,'Цифр десять.');
});
test('stop, seek and topic changes cancel heading delays',()=>{
  for(const action of ['stopSpeech()',"stopSpeech();currentTopic={id:999}",'seekSpeech(2)']){
    const f=fixture([{lang:'ru-RU'}]);f.run("currentExplanation='### Заголовок\\nПервое. Второе.';toggleSpeech()");
    f.spoken[0].onend();f.run(action);const count=f.spoken.length;f.tick(1000);
    assert.equal(f.spoken.length,count);assert.equal(f.run('speechGapTimer'),null);
  }
});
test('labelled digit ranges are not subtraction; arithmetic stays minus',()=>{
  const f=fixture();
  for(const source of ['Единицы (1-9)','Единицы (1–9)','Цифры (0 — 9)','Десятки (10-90)']){
    const spoken=f.run(`textToSpeechFormat(${JSON.stringify(source)})`);
    assert.match(spoken,/от \d+ до \d+/);assert.doesNotMatch(spoken,/минус/);
  }
  assert.equal(f.run(`textToSpeechFormat('(7 - 3) = 4')`),'(7 минус 3) равно 4');
  assert.equal(f.run(`textToSpeechFormat('7 – 3 = 4')`),'7 минус 3 равно 4');
});
test('arithmetic, comparisons, negative and decimal numbers retain meaning',()=>{
  const f=fixture();
  for(const [source,expected] of [
    ['7 - 3 = 4','7 минус 3 равно 4'],['8 : 2 = 4','8 разделить на 2 равно 4'],
    ['2 * 3 = 6','2 умножить на 3 равно 6'],['-5 + 2 = -3','минус 5 плюс 2 равно минус 3'],
    ['3 < 5; 5 ≥ 3; 2 ≠ 4','3 меньше 5; 5 больше или равно 3; 2 не равно 4'],
    ['1.5 / 0.5 = 3','1.5 разделить на 0.5 равно 3'],['6 × 2 ÷ 3','6 умножить на 2 разделить на 3']
  ]) assert.equal(f.run(`textToSpeechFormat(${JSON.stringify(source)})`),expected);
  assert.equal(f.run(`speechFragments('Число 1.5 больше 1. Число 2 больше 1.').length`),2);
  assert.equal(f.run(`speechFragments('Число 1.5 больше 1. Число 2 больше 1.')[0]`),'Число 1.5 больше 1.');
});
test('seek while speaking restarts chosen fragment and ignores canceled callbacks',()=>{
  const f=fixture([{lang:'ru-RU'}]);
  f.run("currentExplanation='Первое предложение. Второе предложение. Третье предложение.';toggleSpeech()");
  const old=f.spoken[0];f.run('seekSpeech(2)');
  assert.equal(f.spoken.at(-1).text,'Третье предложение.');
  old.onend();old.onerror({error:'interrupted'});assert.equal(f.run('speechIndex'),2);
  f.run('seekSpeech(0)');assert.equal(f.spoken.at(-1).text,'Первое предложение.');
  f.spoken.at(-1).onend();assert.equal(f.spoken.at(-1).text,'Второе предложение.');
});
test('seek on pause stays silent until Continue; stop clears player',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.run("currentExplanation='Первое. Второе. Третье.';toggleSpeech();toggleSpeech();seekSpeech(2)");
  assert.equal(f.spoken.length,1);assert.equal(f.run('speechState'),'paused');
  f.run('toggleSpeech()');assert.equal(f.spoken.at(-1).text,'Третье.');
  f.run('stopSpeech()');assert.equal(f.run('speechParts.length'),0);
  assert.equal(f.elements.get('speech-seek').hidden,true);f.run('seekSpeech(1)');assert.equal(f.spoken.length,2);
});
test('speech errors and thrown start show retry instead of success',()=>{
  for(const thrown of [false,true]){
    const f=fixture([{lang:'ru-RU'}]);if(thrown)f.synth.speak=()=>{throw new Error('Denied');};
    f.run('toggleSpeech()');if(!thrown)f.spoken[0].onerror({error:'language-unavailable'});
    assert.equal(f.run('speechState'),'idle');assert.match(f.message(),/Не получилось запустить/);assert.equal(f.timers.size,0);
  }
});
test('silent start has bounded wait and stop cancels watchdog',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.synth.silent=true;f.run('toggleSpeech()');f.tick(7000);
  assert.equal(f.run('speechState'),'idle');assert.match(f.message(),/Не получилось запустить/);
  f.run('toggleSpeech();stopSpeech()');f.tick(7000);assert.equal(f.elements.get('speech-support-notice').hidden,true);
});
test('old stored preferences are ignored and settings UI is absent',()=>{
  const storage=new Map([['mathTutor.speechPreferences.v1',JSON.stringify({voice:'old voice',rate:1.1})]]);
  const f=fixture([{lang:'ru-RU',name:'Current Russian'}],true,storage);
  f.run('toggleSpeech()');assert.equal(f.spoken[0].rate,0.95);assert.equal(f.spoken[0].pitch,1.1);
  assert.equal(f.spoken[0].voice.name,'Current Russian');
  assert.doesNotMatch(html,/id="speech-settings-panel"|id="speech-voice-select"|id="speech-preview-btn"/);
});
(async()=>{
  const f=fixture([{lang:'ru-RU'}]);let copied='';
  f.context.navigator={clipboard:{writeText:async text=>{copied=text;}}};await f.run('copyTutorLink()');
  assert.equal(copied,'https://example.test/tutor');assert.equal(f.elements.get('speech-copy-link-btn').textContent,'Ссылка скопирована');cases++;
  f.context.navigator={};await f.run('copyTutorLink()');assert.match(f.elements.get('speech-copy-link-btn').textContent,/адресной строки/);cases++;
  console.log(`Speech support: ${cases} checks passed`);
})().catch(error=>{console.error(error);process.exitCode=1;});
