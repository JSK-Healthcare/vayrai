"use strict";
(()=>{
 const $=id=>document.getElementById(id),v=id=>$(id).value.trim(),out=(id,t)=>{$(id).textContent=t;},on=(id,fn)=>$(id).addEventListener("click",fn);
 const escape=s=>s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const color=(s,fallback)=>/^#[0-9a-f]{6}$/i.test(s)?s:fallback;
 function download(name,blob){const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);}
 function textFile(name,text,type="text/plain"){download(name,new Blob([text],{type}));}
 function wrap(ctx,text,max){const lines=[];let line="";for(const word of text.split(/\s+/)){if(ctx.measureText((line+" "+word).trim()).width>max&&line){lines.push(line);line=word;}else line=(line+" "+word).trim();}if(line)lines.push(line);return lines;}
 function graphic(){
   const c=$("cr-canvas"),ctx=c.getContext("2d");if(!ctx){out("cr-status","Canvas unavailable.");return false;}
   const h={square:1080,portrait:1350,story:1920}[v("cr-format")]||1080;c.width=1080;c.height=h;
   const accent=color(v("cr-color"),"#48dcc8"),brand=v("cr-brand").slice(0,32),headline=v("cr-head").slice(0,72),cta=v("cr-cta").slice(0,38);
   if(!brand||!headline||!cta){out("cr-status","Complete brand, headline and call to action.");return false;}
   const grad=ctx.createLinearGradient(0,0,1080,h);grad.addColorStop(0,"#061a2d");grad.addColorStop(1,"#103d48");ctx.fillStyle=grad;ctx.fillRect(0,0,1080,h);
   ctx.strokeStyle=accent;ctx.lineWidth=4;ctx.globalAlpha=.3;for(let i=0;i<5;i++){ctx.beginPath();ctx.arc(1040,90,160+i*90,0,Math.PI*2);ctx.stroke();}ctx.globalAlpha=1;
   ctx.fillStyle=accent;ctx.fillRect(82,90,70,9);ctx.font="bold 37px sans-serif";ctx.fillText(brand.toUpperCase(),82,153,916);
   ctx.fillStyle="#ffffff";ctx.font="bold 82px sans-serif";const lines=wrap(ctx,headline,910);const y=Math.max(265,h*.45-lines.length*46);lines.forEach((line,i)=>ctx.fillText(line,82,y+i*94,916));
   ctx.fillStyle="#ffffff";ctx.font="32px sans-serif";ctx.fillText(cta,82,h-140,916);ctx.fillStyle=accent;ctx.fillRect(82,h-94,916,6);
   out("cr-status","Created "+c.width+" × "+c.height+" graphic locally. Review before use.");return true;
 }
 on("cr-render",graphic);on("cr-download",()=>{if(graphic())$("cr-canvas").toBlob(blob=>{if(blob)download("vayrai-graphic.png",blob);else out("cr-status","PNG export unavailable.");},"image/png");});
 let research="";
 function researchPlan(){
  const topic=v("rs-topic"),region=v("rs-region"),focus=v("rs-focus");$("rs-search").hidden=true;
  if(!topic||!region||topic.length>100||region.length>60){research="";out("rs-result","Enter topic and geography.");return false;}
  const criteria={market:"Demand indicators, market size estimates and recent changes",competitor:"Named competitors, actual offerings and differentiators",price:"Comparable price units, inclusions, taxes and observation dates"}[focus];
  if(!criteria)return false;
  const query=topic+" "+region+" "+({market:"market demand report",competitor:"competitors services",price:"prices comparison"}[focus]);
  research="RESEARCH BRIEF\nTopic: "+topic+"\nRegion: "+region+"\nCriteria: "+criteria+"\n\n1. Start with official statistics, provider websites and dated industry reports.\n2. Record exact source URL, publication date and relevant observation.\n3. Compare like-for-like and flag uncertain or conflicting evidence.\n4. Separate observations from assumptions; do not invent rankings or market sizes.\n\nSuggested search: "+query+"\nNo research has been performed.";
  out("rs-result",research);$("rs-search").href="https://www.google.com/search?q="+encodeURIComponent(query);$("rs-search").hidden=false;return true;
 }
 on("rs-run",researchPlan);on("rs-export",()=>{if(researchPlan())textFile("vayrai-research-brief.txt",research);});
 let voices=[];
 function refreshVoices(){
   const select=$("vo-voice");select.replaceChildren();
   if(!("speechSynthesis" in window)){out("vo-status","Speech synthesis unavailable on this browser.");return;}
   voices=window.speechSynthesis.getVoices().filter(x=>x.localService===true);
   voices.forEach((voice,i)=>{const option=document.createElement("option");option.value=String(i);option.textContent=voice.name+" ("+voice.lang+")";select.append(option);});
   out("vo-status",voices.length?voices.length+" local voice(s) available.":"No local-service voice available; no cloud fallback.");
 }
 on("vo-speak",()=>{if(!voices.length||!v("vo-text")){out("vo-status","A local voice and text are required.");return;}const voice=voices[Number(v("vo-voice"))];if(!voice||!voice.localService)return;window.speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(v("vo-text").slice(0,2000));u.voice=voice;u.rate=Number(v("vo-rate"))||1;u.onend=()=>out("vo-status","Reading finished.");u.onerror=()=>out("vo-status","Device speech failed.");window.speechSynthesis.speak(u);out("vo-status","Reading with local device voice.");});
 on("vo-stop",()=>{if("speechSynthesis" in window)window.speechSynthesis.cancel();out("vo-status","Stopped.");});
 function builder(){
   const d={brand:v("bu-brand").slice(0,60),title:v("bu-title").slice(0,100),copy:v("bu-copy").slice(0,500),cta:v("bu-cta").slice(0,40),accent:color(v("bu-color"),"#0c6b62")};
   if(!d.brand||!d.title||!d.copy||!d.cta){out("bu-status","Complete all fields.");return null;}
   out("bu-p-brand",d.brand);out("bu-p-title",d.title);out("bu-p-copy",d.copy);out("bu-p-cta",d.cta);$("bu-p-cta").style.backgroundColor=d.accent;
   out("bu-status","Preview ready. The exported CTA is a visual placeholder, not a functional link.");return d;
 }
 function markup(d){return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>'+escape(d.brand)+'</title><style>body{margin:0;background:#edf8f5;color:#08263a;font:18px/1.6 system-ui,sans-serif}main{max-width:860px;padding:clamp(24px,8vw,100px);margin:auto}h1{font-size:clamp(32px,6vw,64px);line-height:1.08;overflow-wrap:anywhere}p{white-space:pre-wrap;overflow-wrap:anywhere}span{display:inline-block;padding:12px 18px;background:'+d.accent+';color:white;border-radius:10px}small{font-weight:bold}</style></head><body><main><small>'+escape(d.brand)+'</small><h1>'+escape(d.title)+'</h1><p>'+escape(d.copy)+'</p><span>'+escape(d.cta)+'</span><p><small>Draft landing page — CTA placeholder; review before publishing.</small></p></main></body></html>';}
 on("bu-preview",builder);on("bu-download",()=>{const d=builder();if(d)textFile("vayrai-landing-page.html",markup(d),"text/html");});
 function pack(){const node=[...document.querySelectorAll(".mp-data")].find(x=>x.dataset.id===v("mp-pack"));if(!node){out("mp-result","Unknown template.");return null;}const p={version:1,template:node.dataset.id,title:node.dataset.title,project:v("mp-project").slice(0,100)||"Example project",team:JSON.parse(node.dataset.team),tasks:JSON.parse(node.dataset.tasks),mode:"draft_only",external_actions:0};out("mp-result",p.title+"\nProject: "+p.project+"\nTeam: "+p.team.join(", ")+"\n\n"+p.tasks.map((t,i)=>(i+1)+". "+t).join("\n")+"\nHuman review required.");return p;}
 on("mp-run",pack);on("mp-export",()=>{const p=pack();if(p)textFile("vayrai-workflow.json",JSON.stringify(p,null,2),"application/json");});
 on("en-run",()=>{const role=v("en-role"),action=v("en-action"),node=[...document.querySelectorAll(".en-data")].find(x=>x.dataset.role===role);const allowed=node&&JSON.parse(node.dataset.allowed).includes(action);out("en-result",(allowed?"ALLOWED":"DENIED")+" — sample role "+role+" / "+action+"\nSimulation only. No real account permissions changed.");});
 graphic();builder();refreshVoices();if("speechSynthesis" in window)window.speechSynthesis.addEventListener("voiceschanged",refreshVoices);
})();
