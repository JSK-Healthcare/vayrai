const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const source=fs.readFileSync("app/static/nexus-command.js","utf8");
function boot(){
 const elements=new Map(),store=new Map();
 const el=id=>{if(!elements.has(id))elements.set(id,{value:"",textContent:"",hidden:false,files:[],handlers:{},addEventListener(event,fn){this.handlers[event]=fn;},replaceChildren(){},append(){}});return elements.get(id);};
 const document={getElementById:el,createElement:()=>({append(){},addEventListener(){}})};
 vm.runInNewContext(source,{document,localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},URL,Blob,setTimeout,clearTimeout});
 return {el,store,click:id=>el(id).handlers.click()};
}
test("command routes matching intents without executing",()=>{
 const x=boot();x.el("cmd-input").value="Calculate product profit margin";x.click("cmd-run");
 assert.match(x.el("cmd-result").textContent,/COMMERCE/);
 assert.equal(x.el("cmd-link").href,"#commerce");
 x.el("cmd-input").value="unknown";x.click("cmd-run");assert.equal(x.el("cmd-link").hidden,true);
});
test("local brand save and clear",()=>{
 const x=boot();x.el("mem-brand").value="Sample";x.el("mem-facts").value="Public fact";x.click("mem-save");
 assert.equal(JSON.parse([...x.store.values()][0]).brand,"Sample");
 x.click("mem-clear");assert.equal(x.store.size,0);
});
test("autopilot rehearsal stop gate and reset",()=>{
 const x=boot();x.click("auto-stop");x.click("auto-run");assert.match(x.el("auto-result").textContent,/STOPPED/);
 x.click("auto-reset");x.click("auto-run");assert.match(x.el("auto-result").textContent,/External actions: 0/);
});
test("commerce contribution and invalid fees",()=>{
 const x=boot();for(const [key,v] of Object.entries({price:299,cost:100,fee:15,fulfil:30,target:100}))x.el("co-"+key).value=String(v);
 x.click("co-run");assert.match(x.el("co-result").textContent,/124\.15/);
 x.el("co-fee").value="101";x.click("co-run");assert.match(x.el("co-result").textContent,/valid non-negative/);
});
test("connect does not authorize and ledger rejects non-HTTPS",()=>{
 const x=boot();x.el("con-provider").value="Shopify";x.el("con-scope").value="write";x.click("con-run");assert.match(x.el("con-result").textContent,/NOT CONNECTED/);
 x.el("intel-claim").value="Sample";x.el("intel-url").value="http://example.com";x.el("intel-date").value="2026-12-06";x.el("intel-state").value="unverified";x.click("intel-add");assert.match(x.el("intel-result").textContent,/HTTPS/);
});