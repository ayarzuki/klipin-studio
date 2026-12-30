// Test the actual provider-control logic without a browser or cloud credentials.
// The editor is a single static module; isolate this pure DOM-control section
// from renderer state with a small DOM double.
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const source=fs.readFileSync(new URL("../dist/app.js",import.meta.url),"utf8");
const html=fs.readFileSync(new URL("../dist/index.html",import.meta.url),"utf8");
const begin=source.indexOf("const sttLabels =");
const end=source.indexOf("function updateActions()",begin);
assert.ok(begin>=0&&end>begin);
const ids=["aiProvider","autoProvider","aiModel","autoModel","aiProviderFallback","autoProviderFallback","autoTranscript","asrStatus","autoSttStatus","transcribeAI"];
const controls=Object.fromEntries(ids.map(id=>[id,{value:id==="autoTranscript"?"auto":"local",disabled:false,checked:false,
  options:id.endsWith("Provider")?["local","deepgram","elevenlabs"].map(value=>({value,textContent:""})):[],
  textContent:"",addEventListener(){}}]));
ids.forEach(id=>assert.match(html,new RegExp('id="'+id+'"')));
const state={captions:[]};
const health={ok:true,ffmpeg:true,stt_default_provider:"deepgram",stt_providers:{local:{configured:false},
  deepgram:{configured:true},elevenlabs:{configured:true}}};
const ctx=vm.createContext({health,state,$:id=>controls[id],valid:()=>true,jobBusy:false});
vm.runInContext(source.slice(begin,end),ctx);
const sync=()=>vm.runInContext("syncSttControls()",ctx);
sync();
assert.equal(controls.aiProvider.value,"deepgram");
assert.equal(controls.autoModel.disabled,true);
assert.equal(controls.aiProviderFallback.disabled,false);
assert.equal(controls.aiProviderFallback.checked,false);
controls.aiProviderFallback.checked=true;sync();
assert.match(controls.asrStatus.textContent,/atau ElevenLabs/);
state.captions=[{start:0,end:1,text:"Existing"}];sync();
assert.equal(controls.autoProvider.disabled,true);
assert.match(controls.autoSttStatus.textContent,/tidak memanggil STT/);
controls.autoTranscript.value="fresh";sync();
assert.equal(controls.autoProvider.disabled,false);
controls.autoProvider.value="local";sync();
assert.equal(controls.autoModel.disabled,false);
assert.equal(controls.autoProviderFallback.disabled,true);
health.stt_providers.elevenlabs.configured=false;sync();
assert.equal(controls.aiProviderFallback.checked,false);
assert.equal(controls.aiProviderFallback.disabled,true);
assert.match(controls.asrStatus.textContent,/belum dikonfigurasi/);
console.log("v0.7.1: STT UI control and SRT bypass checks passed (DOM double; not a browser test).");
