const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const code=fs.readFileSync("app/static/nexus-studio.js","utf8");
function boot(){
 const elements=new Map(),exports=[];
 const el=id=>{if(!elements.has(id))elements.set(id,{value:"",textContent:"",hidden:false,style:{},handlers:{},addEventListener(event,fn){this.handlers[event]=fn;},replaceChildren(){},append(){}});return elements.get(id);};
 const context={createLinearGradient(){return {addColorStop(){}};},fillRect(){},beginPath(){},arc(){},stroke(){},fillText(){},measureText(s){return {width:s.length*40};}};
 el("cr-canvas").getContext=()=>context;
 el("cr-canvas").toBlob=fn=>fn(new Blob(["png"],{type:"image/png"}));
 for(const [k,val] of Object.entries({"cr-brand":"Brand","cr-head":"Headline","cr-cta":"Read more","cr-format":"portrait","cr-color":"#48dcc8","bu-brand":"Example","bu-title":"<script>alert(1)</script>","bu-copy":"A & B","bu-cta":"Read more","bu-color":"#0c6b62","rs-topic":"Accounting","rs-region":"South Africa","rs-focus":"market","mp-pack":"launch","en-role":"editor","en-action":"publish"}))el(k).value=val;
 const document={getElementById:el,createElement:()=>({click(){},remove(){}}),body:{append(){}},querySelectorAll(sel){return sel===".mp-data"?[{dataset:{id:"launch",title:"Launch",team:'["Content"]',tasks:'["Draft"]'}}]:[{dataset:{role:"editor",allowed:'["view","draft"]'}}];}};
 vm.runInNewContext(code,{document,window:{},Blob,URL:{createObjectURL(b){exports.push(b);return "blob:local";},revokeObjectURL(){}},setTimeout:()=>{}});
 return {el,exports,click:id=>el(id).handlers.click()};
}
test("graphic dimensions and PNG download",()=>{const x=boot();assert.equal(x.el("cr-canvas").height,1350);x.click("cr-download");assert.equal(x.exports[0].type,"image/png");});
test("website builder safely escapes user input",async()=>{const x=boot();x.click("bu-download");const html=await x.exports[0].text();assert.ok(html.includes("&lt;script&gt;"));assert.ok(!html.includes("<script>"));assert.ok(html.includes("A &amp; B"));});
test("research is a manual plan rather than claimed research",()=>{const x=boot();x.click("rs-run");assert.match(x.el("rs-result").textContent,/No research has been performed/);assert.match(x.el("rs-search").href,/https:\/\/www.google.com\/search\?q=/);});
test("template export remains draft and enterprise denies publishing",async()=>{const x=boot();x.click("mp-export");const data=JSON.parse(await x.exports[0].text());assert.equal(data.external_actions,0);x.click("en-run");assert.match(x.el("en-result").textContent,/DENIED/);x.el("en-action").value="draft";x.click("en-run");assert.match(x.el("en-result").textContent,/ALLOWED/);});
test("no cloud fallback when local speech unavailable",()=>{const x=boot();assert.match(x.el("vo-status").textContent,/unavailable/);x.click("vo-speak");assert.match(x.el("vo-status").textContent,/required/);});