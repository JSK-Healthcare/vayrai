"use strict";
(() => {
 const $=id=>document.getElementById(id);
 const out=(id,value)=>{$(id).textContent=value;};
 const value=id=>$(id).value.trim();
 const bind=(id,event,fn)=>$(id).addEventListener(event,fn);
 const memoryKey="vayrai-command-brand-v1";
 const ledger=[];
 let stopped=false,visionRun=0;
 function exportJson(name,data){
   const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
   const a=document.createElement("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 function route(text){
   const routes=[
     ["vision",/\b(image|photo|video|file|document|inspect|metadata)\b/i,"Inspect local media or text metadata."],
     ["commerce",/\b(profit|margin|cost|price|pricing|inventory|product|commerce|shopify)\b/i,"Calculate product unit economics."],
     ["connect",/\b(connect|integration|oauth|permission|authorize|authorise|account)\b/i,"Prepare an integration authorization checklist."],
     ["memory",/\b(memory|brand|knowledge|remember|facts|voice)\b/i,"Review or organize approved brand knowledge."],
     ["intelligence",/\b(research|competitor|evidence|source|market|verify)\b/i,"Document evidence and source review status."],
     ["autopilot",/\b(workflow|automate|autopilot|trigger|schedule|rehearse)\b/i,"Rehearse a workflow with a human approval gate."],
     ["lab",/\b(campaign|content|caption|marketing|social|lead|growth)\b/i,"Explore campaign and growth planning."]];
   return routes.filter(r=>r[1].test(text));
 }
 bind("cmd-run","click",()=>{
   const prompt=value("cmd-input"),r=route(prompt);
   $("cmd-link").hidden=true;
   if(!prompt){out("cmd-result","Enter a task first.");return;}
   if(!r.length){out("cmd-result","No clear supported intent. Choose one of the seven workspaces above.");return;}
   out("cmd-result",r.map(x=>x[0].toUpperCase()+": "+x[2]).join("\n")+" \n\nNo action executed. Review the suggested route.");
   $("cmd-link").href=r[0][0]==="lab"?"/nexus/lab":"#"+r[0][0];$("cmd-link").hidden=false;
 });
 function videoMetadata(file){
   return new Promise((resolve,reject)=>{
     const video=document.createElement("video");const url=URL.createObjectURL(file);
     let settled=false;
     const timer=setTimeout(()=>finish(null),5000);
     function finish(data){if(settled)return;settled=true;clearTimeout(timer);video.onloadedmetadata=null;video.onerror=null;video.removeAttribute("src");video.load();URL.revokeObjectURL(url);data?resolve(data):reject(Error("Video metadata unavailable."));}
     video.preload="metadata";
     video.onloadedmetadata=()=>finish({width:video.videoWidth,height:video.videoHeight,duration:video.duration});
     video.onerror=()=>finish(null);video.src=url;
   });
 }
 bind("vision-run","click",async()=>{
   const seq=++visionRun,file=$("vision-file").files[0];
   if(!file){out("vision-result","Select a file.");return;}
   if(file.size>20*1024*1024){out("vision-result","File exceeds 20 MB limit.");return;}
   const base="File: "+file.name+"\nSize: "+file.size.toLocaleString()+" bytes";
   out("vision-result","Inspecting locally…");
   try{
     let result;
     if(["image/png","image/jpeg","image/webp"].includes(file.type)){
       // Decode only bounded files; no uploads, OCR or image inference.
       if(file.size>8*1024*1024)throw Error("Images must be 8 MB or less.");
       const bmp=await createImageBitmap(file);
       try{result="\nImage dimensions: "+bmp.width+" × "+bmp.height+" px\nAspect ratio: "+(bmp.width/bmp.height).toFixed(2);}
       finally{bmp.close();}
     }else if(["video/mp4","video/webm"].includes(file.type)){
       const m=await videoMetadata(file);result="\nVideo dimensions: "+m.width+" × "+m.height+" px\nDuration: "+(Number.isFinite(m.duration)?m.duration.toFixed(2)+" seconds":"Unknown");
     }else if(["text/plain","text/csv","text/markdown"].includes(file.type)||(!file.type&&/\.(txt|csv|md)$/i.test(file.name))){
       if(file.size>1024*1024)throw Error("Text files must be 1 MB or less.");
       const text=await file.text(),words=text.trim()?text.trim().split(/\s+/u).length:0;
       result="\nCharacters: "+text.length+"\nWords: "+words+"\nLines: "+(text?text.split(/\r\n|\r|\n/).length:0);
     }else throw Error("Unsupported file type. Use PNG, JPEG, WebP, TXT, CSV, MD, MP4 or WebM.");
     if(seq===visionRun)out("vision-result",base+result+"\nLocal inspection only.");
   }catch(e){if(seq===visionRun)out("vision-result",base+"\nInspection unavailable: "+e.message);}
 });
 function brand(){return {version:1,brand:value("mem-brand"),facts:value("mem-facts"),rules:value("mem-rules")};}
 function validateBrand(d){return d&&d.version===1&&[["brand",100],["facts",2000],["rules",1500]].every(([k,n])=>typeof d[k]==="string"&&d[k].length<=n);}
 function applyBrand(d){$("mem-brand").value=d.brand;$("mem-facts").value=d.facts;$("mem-rules").value=d.rules;}
 try{const saved=localStorage.getItem(memoryKey);if(saved){const d=JSON.parse(saved);if(validateBrand(d)){applyBrand(d);out("mem-result","Loaded knowledge saved on this device.");}}}catch(_){out("mem-result","Local storage unavailable or invalid; export is still available.");}
 bind("mem-save","click",()=>{const d=brand();if(!d.brand){out("mem-result","Enter a brand name.");return;}try{localStorage.setItem(memoryKey,JSON.stringify(d));out("mem-result","Saved locally on this device. Not encrypted or synchronized.");}catch(_){out("mem-result","Could not save locally; export JSON instead.");}});
 bind("mem-export","click",()=>{if(!brand().brand){out("mem-result","Enter a brand name.");return;}exportJson("vayrai-brand-knowledge.json",brand());out("mem-result","Knowledge exported.");});
 bind("mem-clear","click",()=>{applyBrand({brand:"",facts:"",rules:""});try{localStorage.removeItem(memoryKey);out("mem-result","Cleared fields and local saved knowledge. Previously exported files are unaffected.");}catch(_){out("mem-result","Fields cleared; local storage could not be accessed.");}});
 bind("mem-import","change",async()=>{const f=$("mem-import").files[0];if(!f)return;try{if(f.size>20000)throw Error("JSON exceeds limit.");const d=JSON.parse(await f.text());if(!validateBrand(d))throw Error("Invalid knowledge format.");applyBrand(d);out("mem-result","Imported into this tab. Save explicitly to persist.");}catch(e){out("mem-result","Import rejected: "+e.message);}finally{$("mem-import").value="";}});
 bind("con-run","click",()=>{const provider=value("con-provider"),scope=value("con-scope");out("con-result",provider+" — proposed "+scope+" scope\n1. Verify account ownership and provider requirements.\n2. Register the application and approved redirect URLs.\n3. Request least-privilege permissions; store tokens in a server-side vault.\n4. Test in sandbox with a separate test account.\n5. Document token revocation, audit logging and data retention.\n"+(scope==="write"?"6. Require explicit approval for each write, publication or payment.":"6. Block external writes.")+"\nStatus: NOT CONNECTED.");});
 bind("auto-run","click",()=>{if(stopped){out("auto-result","STOPPED — rehearsal blocked until reset.");return;}out("auto-result","1. Simulated trigger: "+value("auto-trigger")+"\n2. Check consent, scope and spend limits.\n3. Draft-only action: "+value("auto-action")+"\n4. Human approval gate: BLOCKED\nExternal actions: 0 • Spend: 0");});
 bind("auto-stop","click",()=>{stopped=true;out("auto-result","STOPPED — subsequent rehearsals blocked in this tab.");});
 bind("auto-reset","click",()=>{stopped=false;out("auto-result","Idle — reset complete. No schedule or external execution.");});
 function num(id,max){const el=$(id),n=Number(el.value);if(!el.value.trim()||!Number.isFinite(n)||n<0||n>max)throw Error("Enter valid non-negative amounts and a fee between 0 and 100.");return n;}
 bind("co-run","click",()=>{try{const p=num("co-price",1e6),c=num("co-cost",1e6),f=num("co-fee",100)/100,h=num("co-fulfil",1e6),target=num("co-target",1e6),contribution=p*(1-f)-c-h;const fmt=n=>n.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});out("co-result","Platform fee: "+fmt(p*f)+"\nContribution per unit: "+fmt(contribution)+"\nContribution margin: "+(p?fmt(contribution/p*100)+"%":"N/A")+"\nBreak-even price: "+(f<1?fmt((c+h)/(1-f)):"N/A at 100% fee")+"\nPrice for target contribution: "+(f<1?fmt((c+h+target)/(1-f)):"N/A at 100% fee"));}catch(e){out("co-result",e.message);}});
 function renderLedger(){const root=$("intel-list");root.replaceChildren();ledger.forEach((r,i)=>{const div=document.createElement("div");div.className="cmd-result";const p=document.createElement("p");p.textContent=r.claim+"\n"+r.url+"\n"+r.date+" • "+r.status;div.append(p);const b=document.createElement("button");b.type="button";b.textContent="Remove record";b.addEventListener("click",()=>{ledger.splice(i,1);renderLedger();});div.append(b);root.append(div);});out("intel-result",ledger.length+" evidence record(s). No URLs have been fetched.");}
 bind("intel-add","click",()=>{try{const claim=value("intel-claim"),source=value("intel-url"),date=value("intel-date"),status=value("intel-state");if(!claim||claim.length>350||!source||source.length>400||!date||!["unverified","reviewed"].includes(status))throw Error("Complete the claim, source URL and date.");const u=new URL(source);if(u.protocol!=="https:"||u.username||u.password)throw Error("Use a valid HTTPS source without credentials.");if(ledger.length>=30)throw Error("Maximum 30 records per tab.");ledger.push({claim,url:u.href,date,status});$("intel-claim").value="";$("intel-url").value="";renderLedger();}catch(e){out("intel-result",e.message);}});
 bind("intel-export","click",()=>{if(!ledger.length){out("intel-result","Add an evidence record first.");return;}exportJson("vayrai-evidence-ledger.json",{version:1,records:ledger});});
 bind("intel-clear","click",()=>{ledger.length=0;renderLedger();});
})();
