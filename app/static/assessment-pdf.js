/* Browser-local PDF: standard PDF fonts, official brand image, paginated selectable text.
   No assessment answers are uploaded for document generation. */
"use strict";
(function(root){
 const ascii=s=>String(s??"").replace(/[\u2018\u2019]/g,"'").replace(/[\u201c\u201d]/g,'"').replace(/[\u2013\u2014]/g,"-").replace(/\u2192/g,"->").replace(/\u2022/g,"-").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").replace(/[^\x20-\x7e\n]/g,"?");
 const plain=s=>String(s??"").replace(/\s+/g," ").trim();
 const lower=s=>plain(s).toLowerCase();
 function compose(a,r,evidence){
   const sections=[];const section=(title,paragraphs)=>sections.push({title,paragraphs:paragraphs.filter(Boolean)});
   const channel=r.context[1].split("Primary channel: ")[1]?.replace(/\.$/,"")||"Not specified";
   const objective=r.context[2].split("Reported bottleneck:")[0].replace("Objective: ","").replace(/\.\s*$/,"");
   const challenge=r.context[2].split("Reported bottleneck: ")[1]?.replace(/\.$/,"")||"Not specified";
   const who={b2b:"business customers",b2c:"individual consumers",mixed:"both business and consumer customers",community:"members or community participants"}[a.model];
   const location=plain(a.location)||"the stated market";
   const offer=plain(a.offer);
   section("Executive summary",[
    r.business+" provides "+offer+" to "+who+" in "+location+". The stated goal is to "+lower(objective)+". The main challenge reported is "+lower(challenge)+".",
    a.channel==="none"?"There is no consistent marketing channel at present, so the immediate task is to create a repeatable way for prospective customers to discover the business and make an enquiry.": "The current main marketing channel is "+channel+". Start by measuring how many qualified enquiries and sales it produces.",
    r.summary,
    "Our recommendation is to start with a small, measurable improvement rather than increase marketing expenditure before the business knows what works."
   ]);
   const sites=Array.isArray(evidence?.sites)?evidence.sites:[];
   const web=[];
   if(!sites.length)web.push(evidence?.status||"Website research was not completed. No website performance or market position is assumed.");
   for(let i=0;i<sites.length;i++){
    const site=sites[i],home=site.homepage||{},tech=site.technical||{},scores=tech.scores||{};
    web.push((i===0?"Your website: ":"Competitor website: ")+site.url);
    if(home.status==="observed"){
      web.push("Public homepage inspected "+home.retrieved+". Source: "+home.url);
      if(home.title)web.push("Page title: "+plain(home.title));
      if(home.description)web.push("Search description: "+plain(home.description));
      if(home.heading)web.push("Main heading: "+plain(home.heading));
      if(home.sections?.length)web.push("Other topics on the homepage: "+home.sections.map(plain).join("; ")+".");
      if(home.calls_to_action?.length)web.push("Links that invite a customer to take action: "+home.calls_to_action.map(plain).join("; ")+".");
      else if(i===0)web.push("No obvious enquiry, quotation, demonstration or purchase link was found in the retrieved HTML. Check the live page and make the next step easy to find if needed.");
      if(!home.title||!home.heading)web.push("A clear title or main heading was not found in the retrieved homepage HTML. Check the visible page before changing it.");
      if(i===0)web.push("Check whether the homepage makes "+offer+" and the next step obvious to "+who+". The website copy above is evidence, not independent proof of the company's claims.");
    }else web.push("The public homepage could not be inspected. No content findings are assumed.");
    const labels={performance:"Mobile performance",accessibility:"Accessibility","best-practices":"Technical best practices",seo:"Technical SEO"};
    const measured=Object.entries(scores).filter(([k,v])=>Object.hasOwn(labels,k)&&Number.isFinite(v)&&v>=0&&v<=100);
    if(measured.length){web.push("Google PageSpeed Insights ("+(tech.fetched_at||"date unavailable")+"): "+measured.map(([k,v])=>labels[k]+" "+v+"/100").join("; ")+".");if(tech.recommendations?.length)web.push("Technical items to review: "+tech.recommendations.join("; ")+".");}
    else web.push("No verified technical scores were returned.");
   }
   if(sites.length===2){const x=sites[0].technical?.scores||{},y=sites[1].technical?.scores||{};const shared=Object.keys(x).filter(k=>Number.isFinite(x[k])&&Number.isFinite(y[k]));if(shared.length)web.push("Relative website comparison (your site versus the supplied competitor): "+shared.map(k=>k+" "+x[k]+"/100 vs "+y[k]+"/100").join("; ")+". Compare these single mobile test results cautiously.");}
   web.push("This review cannot establish search ranking, traffic, revenue, market share or overall competitive position. Verify those separately using search and sales data.");
   section("Website and market visibility",web);
   section("Three priorities to work on now",r.dimensions.slice(0,3).map((d,i)=>(i+1)+". "+d.name+". "+d.action));
   const industry=[r.industrySpecific[3],r.industrySpecific[4],r.industrySpecific[5]].filter(Boolean);
   if(a.model==="b2b")industry.push("Identify the person who makes the buying decision, the problem they need to solve and what evidence they need before asking for a quotation or demonstration.");
   section("Customer and marketing strategy",[...industry,...r.channels]);
   if(r.coverage>0)section("Business readiness",["You answered "+r.coverage+" of seven optional readiness questions. The average of those answers is "+r.score+"/100; it is not an industry benchmark.",...r.dimensions.filter(d=>d.score!==null).map(d=>d.name+": "+d.score+"/100. "+d.action)]);
   section("90-day action plan",[
     "Days 1-7: Record current enquiry sources, sales outcomes and capacity. Confirm who owns follow-up and select one priority customer group.",
     "Days 8-30: "+r.dimensions[0].action+" Track the result each week.",
     "Days 31-60: "+r.dimensions[1].action+" Compare the results with the first month before expanding.",
     "Days 61-90: "+r.dimensions[2].action+" Review enquiries, sales, delivery workload and costs. Continue the changes that demonstrate value."
   ]);
   const supplied=r.baseline.filter(s=>!s.includes("not available")&&!s.includes("incomplete"));
   section("Measuring success",[
    "Keep a simple weekly record of "+r.metrics[0]+", "+r.metrics[1]+" and "+r.metrics[2]+". Also record where enquiries come from and the time or money spent winning and serving customers.",
    ...supplied,
    ...(supplied.length===0?["No comparable financial or conversion figures were supplied, so there is no reliable revenue, conversion or return-on-investment estimate. Record 30 days of actual results before setting numerical targets."]:[])
   ]);
   section("Important safeguards",[r.governance,"The recommendations are based on your answers and any observed website evidence. They are a starting point for implementation, not a guarantee of sales or an independent business audit."]);
   section("How VAYRAI can support you",["VAYRAI Professional (USD 300 per month) can help turn this plan into reviewed campaign drafts, research, planning and supported workflows. Third-party connections and publishing require separate authorisation. Start with the three priorities above and assess the value delivered before expanding."]);
   return {business:r.business,website:plain(a.website),industry:r.industry,date:new Date().toISOString().slice(0,10),sections};
 }
 function asText(r){return ["VAYRAI | AI-powered business growth","Business growth report: "+r.business,r.website,r.date,...r.sections.flatMap(s=>["",s.title,...s.paragraphs])].join("\n");}
 const esc=s=>ascii(s).replace(/\\/g,"\\\\").replace(/\(/g,"\\(").replace(/\)/g,"\\)");
 function width(s,size,bold=false){let units=0;for(const c of ascii(s))units+=("ilI.,:;!'|".includes(c)?0.29:"MW@%".includes(c)?0.9:" ".includes(c)?0.28:0.58);return units*size*(bold?1.035:1);}
 function wrap(s,max,size,bold=false){const lines=[];let line="";for(const word of ascii(s).split(/\s+/)){if(!word)continue;let part=word;while(width(part,size,bold)>max){let n=1;while(n<part.length&&width(part.slice(0,n+1),size,bold)<=max)n++;if(line){lines.push(line);line="";}lines.push(part.slice(0,n));part=part.slice(n);}const candidate=line?line+" "+part:part;if(width(candidate,size,bold)>max&&line){lines.push(line);line=part;}else line=candidate;}if(line)lines.push(line);return lines;}
 function buildPDF(r,logo){
   const pages=[];let ops=[],y=0;const W=595,H=842,M=48,R=W-M;
   const text=(s,x,yy,size=11,bold=false,col="0.12 0.18 0.24")=>ops.push("BT "+col+" rg /"+(bold?"F2":"F1")+" "+size+" Tf 1 0 0 1 "+x+" "+yy+" Tm ("+esc(s)+") Tj ET");
   function start(){ops=[];ops.push("0.024 0.075 0.13 rg 0 758 595 84 re f","0.07 0.75 0.77 rg 0 755 595 3 re f");
    if(logo){const scale=Math.min(146/logo.width,58/logo.height),w=logo.width*scale,h=logo.height*scale;ops.push("q "+w.toFixed(2)+" 0 0 "+h.toFixed(2)+" 48 "+(770+(58-h)/2).toFixed(2)+" cm /Im1 Do Q");text("VAYRAI",208,808,17,true,"1 1 1");text("AI-powered business growth",208,791,9,false,"0.77 0.91 0.94");}
    else{text("VAYRAI",48,804,22,true,"1 1 1");text("AI-powered business growth",48,785,10,false,"0.77 0.91 0.94");}
    y=724;
   }
   function finish(){ops.push("0.81 0.87 0.9 RG 48 48 m 547 48 l S");text("VAYRAI  |  www.vayrai.com",48,32,9,false,"0.30 0.40 0.48");text("Page "+(pages.length+1),505,32,9,false,"0.30 0.40 0.48");pages.push(ops.join("\n"));}
   function room(n){if(y-n<65){finish();start();}}
   function paragraph(s){const lines=wrap(s,R-M,11);for(const l of lines){room(16);text(l,M,y);y-=16;}y-=8;}
   function heading(s){const lines=wrap(s,R-M,14,true);room(lines.length*20+36);y-=7;for(const l of lines){text(l,M,y,14,true,"0.02 0.33 0.38");y-=20;}y-=4;}
   start();text("BUSINESS GROWTH REPORT",M,y,10,true,"0.02 0.42 0.47");y-=29;
   for(const l of wrap(r.business,R-M,25,true)){room(31);text(l,M,y,25,true);y-=31;}
   paragraph(r.industry+"  |  "+r.website+"  |  "+r.date);y-=4;
   for(const s of r.sections){heading(s.title);for(const p of s.paragraphs)paragraph(p);}
   finish();
   const objs=[];const add=x=>{objs.push(x);return objs.length;};const stream=(data,extra="")=>"<< /Length "+data.length+" "+extra+" >>\nstream\n"+data+"\nendstream";
   const catalog=add(""),pageTree=add(""),f1=add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),f2=add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");
   const img=logo?add(stream(logo.binary,"/Type /XObject /Subtype /Image /Width "+logo.width+" /Height "+logo.height+" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode")):null;
   const refs=[];for(const p of pages){const c=add(stream(p));refs.push(add("<< /Type /Page /Parent "+pageTree+" 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 "+f1+" 0 R /F2 "+f2+" 0 R >> "+(img?"/XObject << /Im1 "+img+" 0 R >>":"")+" >> /Contents "+c+" 0 R >>"));}
   objs[catalog-1]="<< /Type /Catalog /Pages "+pageTree+" 0 R >>";objs[pageTree-1]="<< /Type /Pages /Count "+refs.length+" /Kids ["+refs.map(i=>i+" 0 R").join(" ")+"] >>";
   let out="%PDF-1.4\n%\xE2\xE3\xCF\xD3\n";const offsets=[0];for(let i=0;i<objs.length;i++){offsets.push(out.length);out+=(i+1)+" 0 obj\n"+objs[i]+"\nendobj\n";}
   const pos=out.length;out+="xref\n0 "+offsets.length+"\n0000000000 65535 f \n"+offsets.slice(1).map(o=>String(o).padStart(10,"0")+" 00000 n \n").join("")+"trailer\n<< /Size "+offsets.length+" /Root "+catalog+" 0 R >>\nstartxref\n"+pos+"\n%%EOF\n";
   return Uint8Array.from(out,c=>c.charCodeAt(0)&255);
 }
 async function loadLogo(){try{const image=new Image();image.src="/static/vayrai-official-brand.webp";await image.decode();const canvas=document.createElement("canvas");const scale=Math.min(1,450/image.width);canvas.width=Math.max(1,Math.round(image.width*scale));canvas.height=Math.max(1,Math.round(image.height*scale));const ctx=canvas.getContext("2d");ctx.fillStyle="#061322";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);return {width:canvas.width,height:canvas.height,binary:atob(canvas.toDataURL("image/jpeg",0.87).split(",")[1])};}catch(e){return null;}}
 async function download(r){const bytes=buildPDF(r,await loadLogo());const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));const a=document.createElement("a");a.href=url;a.download="VAYRAI-"+ascii(r.business).replace(/[^A-Za-z0-9]+/g,"-").slice(0,70)+"-Growth-Report.pdf";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 const api={compose,asText,buildPDF,download};if(typeof module!=="undefined")module.exports=api;else root.VayraiAssessmentPDF=api;
})(typeof window!=="undefined"?window:globalThis);
