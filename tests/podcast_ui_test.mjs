import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import {openingWindow,drawFrame} from "../dist/engine.js";

const src=fs.readFileSync(new URL("../dist/app.js",import.meta.url),"utf8");
const html=fs.readFileSync(new URL("../dist/index.html",import.meta.url),"utf8");
const controls={autoGraphics:{},autoGraphicsMode:{},motionHint:{}};
const radio={value:"clean"};
const ctx=vm.createContext({$:id=>controls[id], document:{querySelector:()=>radio}});
vm.runInContext(src.slice(src.indexOf("function validPodcast"),src.indexOf("let controlDefaults"))+
  src.slice(src.indexOf("function selectedPodcast"),src.indexOf("for (const option of all('input[name=")),ctx);
assert.match(html,/name="podcastPreset" value="clean" checked/);
assert.match(html,/id="autoTitle" checked/);
for(const [preset,layout] of [["clean","cinematic"],["hybrid","compact"],["cinematic","cinematic"],["clean","cinematic"]]){
  radio.value=preset;
  vm.runInContext("syncPodcast()",ctx);
  assert.equal(controls.autoGraphics.checked,preset!=="clean");
  assert.equal(controls.autoGraphics.disabled,preset==="clean");
  assert.equal(controls.autoGraphicsMode.value,layout);
  assert.equal(controls.autoGraphicsMode.disabled,preset!=="cinematic");
}
const state={openingEnabled:true,start:8,end:23,width:360,aspect:"9:16",theme:"studio",
  title:"Judul uji",cropKeyframes:[],cropX:.5,cropY:.5,zoom:1,motionEnabled:true,
  motionCards:[{layout:"compact",kind:"metric",value:"30 juta",start:8,end:14}]};
assert.deepEqual(openingWindow(state),{end:10,sample:8.45});
assert.equal(openingWindow({...state,end:11}).end,9);
assert.equal(openingWindow({...state,openingEnabled:false}).end,8);
const texts=[];
const canvas={canvas:{},measureText:t=>({width:t.length*10}),save(){},restore(){},clearRect(){},fillRect(){},drawImage(){},
  createLinearGradient:()=>({addColorStop(){}}),fillText(t){texts.push(t)}};
const video={readyState:4,videoWidth:640,videoHeight:360};
drawFrame(canvas,video,state,8.4);
assert.deepEqual(texts,["JUDUL UJI"]);
texts.length=0;
drawFrame(canvas,video,state,10);
assert.deepEqual(texts,["30 juta"]);
texts.length=0;
drawFrame(canvas,video,{...state,openingEnabled:false,motionEnabled:false},12);
assert.deepEqual(texts,["Judul uji"]);
console.log("Podcast preset switches and Canvas timing passed (test doubles).");
