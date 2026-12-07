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
  assert.match(f.spoken[0].text,/Точки/);assert.equal(f.spoken[0].rate,0.85);assert.equal(f.spoken[0].pitch,1.1);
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
  f.spoken[1].onend();assert.equal(f.run('speechState'),'idle');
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
test('settings list contains only unique Russian voices and safe labels',()=>{
  const f=fixture([{lang:'en-US',name:'English'},{lang:'ru-RU',name:'<img onerror=alert(1)>'},{lang:'ru-RU',name:'<img onerror=alert(1)>'},{lang:'ru',name:'Second'}]);
  f.run('renderSpeechSettings()');
  const select=f.elements.get('speech-voice-select');
  assert.equal(select.children.length,3);assert.match(select.children[1].textContent,/<img/);
  assert.equal(select.children[1].innerHTML,undefined);assert.equal(select.disabled,false);
});
test('selected voice and speed apply to both preview and lesson, persist on reload',()=>{
  const voices=[{lang:'ru-RU',name:'First',voiceURI:'a'},{lang:'ru-RU',name:'Second',voiceURI:'b'}];
  const f=fixture(voices);f.run('renderSpeechSettings()');
  f.elements.get('speech-voice-select').value=f.run('speechVoiceKey(russianSpeechVoices()[1])');
  f.elements.get('speech-rate-select').value='1';f.run('saveSpeechSettings();previewSpeechVoice()');
  assert.equal(f.spoken[0].voice.name,'Second');assert.equal(f.spoken[0].rate,1);assert.equal(f.spoken[0].pitch,1.1);
  assert.match(f.spoken[0].text,/Из пятнадцати вычитаем пять/);
  f.run('stopSpeech();toggleSpeech()');assert.equal(f.spoken[1].voice.name,'Second');assert.equal(f.spoken[1].rate,1);
  assert.match(f.spoken[1].text,/Точки/);
  const g=fixture(voices,true,f.storage);g.run('toggleSpeech()');assert.equal(g.spoken[0].voice.name,'Second');assert.equal(g.spoken[0].rate,1);
});
test('preview pause, resume, stop and starting lesson never overlap',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.run('previewSpeechVoice();previewSpeechVoice()');
  assert.equal(f.spoken.length,1);assert.equal(f.run('speechState'),'paused');
  assert.equal(f.elements.get('speech-preview-btn').textContent,'▶ Продолжить пример');
  f.run('previewSpeechVoice()');assert.equal(f.spoken.length,1);assert.equal(f.run('speechState'),'playing');
  const old=f.spoken[0];f.run('stopSpeech();toggleSpeech()');old.onend();
  assert.equal(f.run('speechState'),'playing');assert.equal(f.run('speechPreviewActive'),false);
  f.run('previewSpeechVoice()');assert.equal(f.run('speechPreviewActive'),true);assert.equal(f.spoken.length,3);
});
test('settings change stops old speech, resetting restores original defaults',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.run('renderSpeechSettings();previewSpeechVoice()');
  f.elements.get('speech-rate-select').value='1.1';f.run('saveSpeechSettings()');
  assert.equal(f.run('speechState'),'idle');assert.equal(f.run('speechPreviewActive'),false);
  f.run('resetSpeechSettings();toggleSpeech()');assert.equal(f.spoken[1].rate,0.85);assert.equal(f.spoken[1].pitch,1.1);assert.equal(f.storage.size,0);
});
test('missing saved voice falls back only to Russian and warns in settings',()=>{
  const storage=new Map([['mathTutor.speechPreferences.v1',JSON.stringify({voice:'missing',rate:0.95})]]);
  const f=fixture([{lang:'en-US'},{lang:'ru-RU',name:'Available'}],true,storage);
  f.run('renderSpeechSettings();toggleSpeech()');assert.equal(f.spoken[0].voice.name,'Available');
  assert.match(f.elements.get('speech-settings-status').textContent,/Сохранённый голос сейчас недоступен/);
});
test('malformed storage, invalid speed and non-Russian selection are ignored',()=>{
  for(const value of ['{broken',JSON.stringify({voice:'bad',rate:100})]){
    const f=fixture([{lang:'ru-RU'}],true,new Map([['mathTutor.speechPreferences.v1',value]]));
    f.run('toggleSpeech()');assert.equal(f.spoken[0].rate,0.85);
    f.run('renderSpeechSettings()');f.elements.get('speech-voice-select').value='English';f.elements.get('speech-rate-select').value='99';
    f.run('saveSpeechSettings()');assert.equal(f.run('speechPreferences.voice'),'');assert.equal(f.run('speechPreferences.rate'),0.85);
  }
});
test('denied local storage does not block preference changes or preview',()=>{
  const f=fixture([{lang:'ru-RU'}]);f.context.localStorage={getItem(){throw Error('Denied');},setItem(){throw Error('Denied');},removeItem(){throw Error('Denied');}};
  f.run('renderSpeechSettings()');f.elements.get('speech-rate-select').value='0.95';f.run('saveSpeechSettings();previewSpeechVoice()');
  assert.equal(f.spoken[0].rate,0.95);assert.match(f.elements.get('speech-settings-status').textContent,/Сохранить настройки.*не удалось/);
  f.run('resetSpeechSettings()');assert.equal(f.run('speechPreferences.rate'),0.85);
});
test('opening settings tracks delayed voices, closing removes listener',()=>{
  const f=fixture();f.run("document.getElementById('speech-settings-panel').open=true;speechSettingsToggled()");
  assert.equal(f.elements.get('speech-preview-btn').disabled,true);f.synth.voices=[{lang:'ru-RU',name:'Late'}];f.changed();
  assert.equal(f.elements.get('speech-voice-select').children.length,2);assert.equal(f.elements.get('speech-preview-btn').disabled,false);
  assert.equal(f.spoken.length,0);f.run("document.getElementById('speech-settings-panel').open=false;speechSettingsToggled()");assert.equal(f.listeners.size,0);
});
test('preview is unavailable without a lesson or with no Russian voice',()=>{
  const f=fixture([{lang:'en-US'}]);f.run('renderSpeechSettings()');assert.equal(f.elements.get('speech-preview-btn').disabled,true);
  f.run('previewSpeechVoice()');f.tick(3000);assert.equal(f.spoken.length,0);
  const g=fixture([{lang:'ru-RU'}]);g.run('currentStudent=null;previewSpeechVoice()');assert.equal(g.spoken.length,0);
});
(async()=>{
  const f=fixture([{lang:'ru-RU'}]);let copied='';
  f.context.navigator={clipboard:{writeText:async text=>{copied=text;}}};await f.run('copyTutorLink()');
  assert.equal(copied,'https://example.test/tutor');assert.equal(f.elements.get('speech-copy-link-btn').textContent,'Ссылка скопирована');cases++;
  f.context.navigator={};await f.run('copyTutorLink()');assert.match(f.elements.get('speech-copy-link-btn').textContent,/адресной строки/);cases++;
  console.log(`Speech support: ${cases} checks passed`);
})().catch(error=>{console.error(error);process.exitCode=1;});
