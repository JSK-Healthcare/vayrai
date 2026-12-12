"use strict";
(()=>{
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function field(a,k,max,required=true){const s=String(a[k]??"").trim();if(s.length>max||(!s&&required))throw Error("Review "+k);return s;}
function https(value){if(!value)return "";let u;try{u=new URL(value);}catch(_){throw Error("Use a valid public HTTPS link.");}if(u.protocol!=="https:"||u.username||u.password||u.port||u.hash||!u.hostname.includes("."))throw Error("Use a public HTTPS link without credentials or custom ports.");return u.href;}
function build(a){
 const brand=field(a,"brand",80),offer=field(a,"offer",100),audience=field(a,"audience",100),benefit=field(a,"benefit",180),cta=field(a,"cta",60),url=https(field(a,"url",240,false));
 const color=/^#[0-9a-f]{6}$/i.test(a.color)?a.color:"#0d9488";
 const currency=["USD","ZAR","EUR","GBP","OTHER"].includes(a.currency)?a.currency:"OTHER";
 const n={};for(const k of ["revenue","costs","spend","sales"]){const v=a[k];if(v===""||v==null){n[k]=null;continue;}n[k]=Number(v);if(!Number.isFinite(n[k])||n[k]<0||n[k]>1e12||(k==="sales"&&!Number.isInteger(n[k])))throw Error("Invalid commercial figure.");}
 const money=v=>currency+" "+v.toLocaleString("en-US",{maximumFractionDigits:2});
 const finance=[];
 if(n.revenue!==null&&n.costs!==null&&n.spend!==null)finance.push("Entered-period surplus before unentered taxes, refunds and other costs: "+money(n.revenue-n.costs-n.spend)+". This is not verified profit.");
 else finance.push("Complete comparable revenue, costs and spend before estimating surplus.");
 if(n.spend!==null&&n.sales!==null&&n.sales>0)finance.push("Marketing cost per attributed sale: "+money(n.spend/n.sales)+". Attribution is supplied by you, not independently verified.");
 if(n.revenue!==null&&n.costs!==null&&n.spend!==null&&n.spend>0)finance.push("Total entered revenue / marketing spend: "+(n.revenue/n.spend).toFixed(2)+"×. This is blended, not incremental ad return.");
 const replies={
 positive:"Thank you for taking the time to share your feedback. We appreciate your support.",
 delay:"Thank you for raising this. We are sorry that the communication or timing did not meet your expectations. Please contact our team through our official support channel so we can review the matter privately.",
 quality:"Thank you for letting us know. We take concerns about service quality seriously. Please contact our team privately so we can understand the details and review the appropriate next step.",
 other:"Thank you for your feedback. We would appreciate the opportunity to understand your concern through our official private support channel."
 };
 if(!Object.hasOwn(replies,a.review))throw Error("Select a review theme.");
 const voice="Thank you for contacting "+brand+". We can provide general information about "+offer+". Please tell our team what you need help with. A team member can confirm availability, pricing and the next steps.";
 const plan=[
  brand+" — BUSINESS GROWTH TOOLKIT",
  "Audience: "+audience,"Offer: "+offer,"Approved value proposition: "+benefit,
  "WEEK 1: Clarify the offer and publish a reviewed landing page with a clear enquiry action.",
  "WEEK 2: Create one educational post for "+audience+" explaining "+offer+".",
  "WEEK 3: Review qualified enquiries, response time and completion rate. Check consent before follow-up.",
  "WEEK 4: Compare results with a comparable baseline. Revise one variable at a time; no automatic spending.",
  "CAMPAIGN COPY: "+offer+" — "+benefit+". "+cta+".",
  "RECEPTIONIST SAMPLE: "+voice,
  "REPUTATION RESPONSE DRAFT: "+replies[a.review]+" Review facts and avoid disclosing customer information before posting.",
  "FINANCIAL REVIEW:",...finance,
  "SOURCE AND REVIEW: User-entered facts. Review all claims, permissions and applicable rules. No external posting or revenue guarantee."
 ].join("\n\n");
 const link=url?'<a class="cta" href="'+esc(url)+'">'+esc(cta)+'</a>':'<p class="cta">'+esc(cta)+' — contact the business through its verified contact channel.</p>';
 const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(brand+' | '+offer)+'</title><meta name="description" content="'+esc(benefit)+'"><style>*{box-sizing:border-box}body{margin:0;background:#081b2c;color:#efffff;font:18px system-ui;line-height:1.6}main{max-width:900px;margin:auto;padding:60px 24px}header{color:#9ff5de;font-weight:800;letter-spacing:.1em}h1{font-size:clamp(2rem,6vw,4rem);line-height:1.1}section{background:#12334a;border-radius:18px;padding:24px;margin-top:30px}.cta{display:inline-block;background:'+color+';color:white;padding:14px 22px;border-radius:9px;text-decoration:none}footer{margin-top:40px;color:#bdd4e1;font-size:14px}</style></head><body><main><header>'+esc(brand)+'</header><h1>'+esc(offer)+'</h1><p>'+esc(benefit)+'</p>'+link+'<section><h2>Who we serve</h2><p>'+esc(audience)+'</p><h2>Find out more</h2><p>Contact the business to confirm scope, suitability and availability.</p></section><footer>'+esc(brand)+' · Draft website. Confirm contact details, policies, accessibility and claims before publishing.</footer></main></body></html>';
 return {brand,offer,audience,benefit,cta,color,voice,plan,html,finance};
}
function compare(a){const name=field(a,"competitor",100),source=https(field(a,"source",240)),date=field(a,"date",10),position=field(a,"positioning",240),price=field(a,"price",160,false);if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!Number.isFinite(Date.parse(date))||date>new Date().toISOString().slice(0,10))throw Error("Enter a valid observation date.");return [name,"Observed on: "+date,"Public source: "+source,"Positioning: "+position,"Price / terms: "+(price||"Not supplied"),"Compare these observed facts with your own offer, audience, terms and service limitations. Verify before using in advertising. Not an independent verification."].join("\n");}
if(typeof module!=="undefined"){module.exports={build,compare};return;}
const $=id=>document.getElementById(id),form=$("omni2-form"),status=$("omni2-status"),canvas=$("omni2-canvas");if(!form)return;
let current=null,busy=false;
function download(blob,name){const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);}
function wrap(ctx,text,x,y,max,line,limit){const words=String(text).split(/\s+/);let row="",rows=0;for(const word of words){let w=(row+" "+word).trim();if(ctx.measureText(w).width>max&&row){ctx.fillText(row,x,y);rows++;if(rows>=limit)return;y+=line;row=word;}else row=w;}if(row&&rows<limit)ctx.fillText(row,x,y,max);}
function draw(r,scene=0){const ctx=canvas.getContext("2d"),g=ctx.createLinearGradient(0,0,960,540);g.addColorStop(0,"#061727");g.addColorStop(1,"#143c50");ctx.fillStyle=g;ctx.fillRect(0,0,960,540);ctx.fillStyle=r.color;ctx.fillRect(45,40,870,8);ctx.fillStyle="#9ff5de";ctx.font="bold 30px sans-serif";ctx.fillText(r.brand,50,105,860);ctx.fillStyle="#f1ffff";ctx.font="bold 52px sans-serif";wrap(ctx,[r.offer,r.benefit,r.cta][scene],50,200,860,62,3);ctx.fillStyle="#b9dce6";ctx.font="26px sans-serif";wrap(ctx,scene===0?r.audience:scene===1?"Explore the offer with the business.":r.offer,50,420,860,34,2);ctx.fillStyle=r.color;ctx.fillRect(50,490,300,7);}
form.addEventListener("submit",e=>{e.preventDefault();if(busy)return;try{current=build(Object.fromEntries(new FormData(form)));$("omni2-plan").textContent=current.plan;draw(current);$("omni2-output").hidden=false;status.textContent="Your local business toolkit is ready.";}catch(err){current=null;$("omni2-output").hidden=true;status.textContent=err.message;}});
$("omni2-site").addEventListener("click",()=>{if(current)download(new Blob([current.html],{type:"text/html"}),"business-landing-page.html");});
$("omni2-image").addEventListener("click",()=>{if(current&&!busy){draw(current);canvas.toBlob(b=>{if(b)download(b,"branded-campaign.png");},"image/png");}});
$("omni2-export").addEventListener("click",()=>{if(current)download(new Blob([current.plan],{type:"text/plain;charset=utf-8"}),"business-growth-report.txt");});
$("omni2-voice").addEventListener("click",()=>{if(!current)return;const engine=window.speechSynthesis;if(!engine||!window.SpeechSynthesisUtterance){status.textContent="Local speech is unavailable.";return;}const voice=engine.getVoices().find(v=>v.localService&&v.lang.startsWith("en"));if(!voice){status.textContent="No local English voice available; use the script in your report.";return;}engine.cancel();const utterance=new SpeechSynthesisUtterance(current.voice);utterance.voice=voice;engine.speak(utterance);});
$("omni2-video").addEventListener("click",()=>{if(!current||busy)return;if(!canvas.captureStream||!window.MediaRecorder){status.textContent="Your browser does not support local video recording.";return;}const r=current;let stream,recorder,timer,deadline;try{stream=canvas.captureStream(15);const mime=["video/webm;codecs=vp8","video/webm","video/mp4"].find(t=>MediaRecorder.isTypeSupported(t));recorder=mime?new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:800000}):new MediaRecorder(stream);let chunks=[];busy=true;form.querySelector("button[type=submit]").disabled=true;const finish=()=>{clearInterval(timer);clearTimeout(deadline);stream.getTracks().forEach(t=>t.stop());busy=false;form.querySelector("button[type=submit]").disabled=false;draw(r);};recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};recorder.onstop=()=>{const type=recorder.mimeType||"video/webm";if(chunks.length)download(new Blob(chunks,{type}),"branded-campaign."+(type.includes("mp4")?"mp4":"webm"));finish();status.textContent=chunks.length?"Your local video has been created.":"Video recording returned no data.";};recorder.onerror=()=>{finish();status.textContent="Video recording unavailable.";};const start=performance.now();draw(r,0);recorder.start();timer=setInterval(()=>draw(r,Math.min(2,Math.floor((performance.now()-start)/2000))),100);deadline=setTimeout(()=>{if(recorder.state==="recording")recorder.stop();},6000);status.textContent="Rendering your six-second local video…";}catch(_){if(stream)stream.getTracks().forEach(t=>t.stop());clearInterval(timer);clearTimeout(deadline);busy=false;form.querySelector("button[type=submit]").disabled=false;status.textContent="Video rendering unavailable."; }});
const comp=$("omni2-compare");comp.addEventListener("submit",e=>{e.preventDefault();try{$("omni2-comparison").textContent=compare(Object.fromEntries(new FormData(comp)));}catch(err){$("omni2-comparison").textContent=err.message;}});
form.querySelector("button[type=submit]").disabled=false;comp.querySelector("button[type=submit]").disabled=false;
})();
