const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../frontend/index.html'),'utf8');
const source=html.slice(html.indexOf('        // Answer input formats:'),html.indexOf('        // End answer input formats.'));
const ctx=vm.createContext({});vm.runInContext(source,ctx);
const run=(code)=>vm.runInContext(code,ctx);
for(const [key,valid,invalid] of [
 ['25',['0','123','-5'],['abc','12a','2.5','1e3','12/3']],
 ['2.5',['2','-2,5','.5'],['abc','1.2.3','1e3']],
 ['3/4',['1/2','-3/4'],['1/0','3//4','abcd']],
 ['отрезок',['луч','AB','Ж'],['12','A1','<script>']],
 ['A12',['B24','А9'],['A+2','<b>']],
 ['<',['>','≤','='],['abc','42','<script>']],
 ['x+2',['y-3','2*x'],['hello@home','<script>alert(1);</script>']]
]) {
 for(const value of valid)assert.equal(run(`validAnswerInput({correct:${JSON.stringify(key)}},${JSON.stringify(value)})`),true,`${key}: ${value}`);
 for(const value of invalid)assert.equal(run(`validAnswerInput({correct:${JSON.stringify(key)}},${JSON.stringify(value)})`),false,`${key}: ${value}`);
}
const listeners={};const input={value:'',addEventListener:(name,fn)=>listeners[name]=fn,setSelectionRange(){}};
ctx.input=input;run("bindAnswerInput(input,{correct:'42'})");
input.value='12';listeners.input({});assert.equal(input.value,'12');
input.value='12abc';listeners.input({});assert.equal(input.value,'12','Invalid paste restores previous answer, does not silently extract digits');
input.value='';listeners.input({});assert.equal(input.value,'');
input.value='-';listeners.input({});assert.equal(input.value,'-');assert.equal(run("validAnswerInput({correct:'42'},'-')"),false);
input.value='слово';listeners.input({isComposing:true});assert.equal(input.value,'слово');listeners.compositionend({});assert.equal(input.value,'-');
input.value='74';listeners.focus();input.value='74!';listeners.input({});assert.equal(input.value,'74','Restored draft survives rejected input');
assert.equal(run("validAnswerInput({correct:'1'},'1'.repeat(101),true)"),false);
console.log('Answer formats passed: numeric, decimal, fraction, letters, alphanumeric, symbols, expressions, paste, IME, deletion, restored drafts.');
