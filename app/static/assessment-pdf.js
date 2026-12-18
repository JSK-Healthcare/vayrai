/* Browser-local PDF: standard PDF fonts, official brand image, paginated selectable text.
   No assessment answers are uploaded for document generation. */
"use strict";
(function(root){
 const ascii=s=>String(s??"").replace(/\u00b7/g,"|").replace(/[\u2018\u2019]/g,"'").replace(/[\u201c\u201d]/g,'"').replace(/[\u2013\u2014]/g,"-").replace(/\u2192/g,"->").replace(/\u2022/g,"-").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").replace(/[^\x20-\x7e\n]/g,"?");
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
   const challengeTexts={demand:"The business reports that it is not receiving enough enquiries from suitable customers.",conversion:"Too few enquiries lead to a sale or another agreed outcome.",capacity:"The business reports that it has difficulty delivering the work or serving more customers.",margin:"The business reports that costs are rising or profit margins are under pressure.",retention:"The business reports that too few customers return.",unclear:"The main obstacle to growth has not yet been identified."};
   const challengeText=r.selected.bottleneck.map(k=>challengeTexts[k]).join(" ")||"Reported challenges: "+challenge+". ";
   section("Executive summary",[
    r.business+" provides "+offer+" to "+who+" in "+location+". The aim is to "+new Intl.ListFormat("en",{type:"conjunction"}).format(lower(objective).split("; ")).replace("improve conversion and improve profitability","convert more enquiries into profitable sales")+". "+challengeText,
    r.selected.channel.includes("none")?"There is no consistent marketing channel at present, so the immediate task is to create a repeatable way for prospective customers to discover the business and make an enquiry.": (r.selected.channel.length>1?"You selected these channels. "+channel:"Customers find the business through "+lower(channel).replaceAll(" / "," and "))+". Track qualified enquiries and sales for each channel.",
    r.selected.goal.length===1&&r.selected.goal[0]==="customers"?"Make it easier for the right customers to find and understand the offer. Use existing sales information to identify where opportunities are lost.":r.summary,
    "Before increasing the marketing budget, run the seven-day test below and compare the results with the previous week."
   ]);
   if(r.week){
     const w=r.week;
     section("First week: "+w.title,[w.scenario,"Day 1. "+w.day1,"Days 2-6. "+w.test,"Day 7. "+w.review]);
   }
   section("Your goals and requirements",[
     r.context[0]+".",
     r.sizeAdvice,
     ...r.goalGuidance.map(g=>g.goal+". "+g.action+" "+g.metric+" "+g.test),
     ...r.requestedDimensions.map(d=>d.name+": "+d.action),
     r.industrySpecific[5]
   ]);
   if(r.additional){
     const chunks=[];let remaining=r.additional;while(remaining.length>300){let n=remaining.lastIndexOf(" ",300);if(n<1)n=300;chunks.push(remaining.slice(0,n));remaining=remaining.slice(n).trimStart();}if(remaining)chunks.push(remaining);
     section("Additional business context",[
       ...chunks.map((s,i)=>(i===0?'You wrote, "':'')+s+(i===chunks.length-1?'"':'')),
       ...(r.extraGuidance.length?r.extraGuidance:["Translate the stated requirements into a measurable objective, confirm constraints and assign an owner before implementing."]),
       "Check these suggestions against your goals. They reflect keywords in your notes."
     ]);
   }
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
   const industry=[a.model==="b2b"?"Focus on organisations that need your products or services. Explain the problem you solve, how the offer works and what a buyer should do next.":r.industrySpecific[3],a.location?"Prioritise customers in "+location+" and confirm which areas you can serve reliably. "+r.reach:r.industrySpecific[4]].filter(Boolean);
   if(a.model==="b2b")industry.push("Identify the person who makes the buying decision, the problem they need to solve and what evidence they need before asking for a quotation or demonstration.");
   section("Customer and marketing strategy",[...industry,"Possible channels include "+lower(r.channels[0])+".",...r.channels.slice(1)]);
   if(r.coverage>0)section("Business readiness",["You answered "+r.coverage+" of seven optional readiness questions. The average of those answers is "+r.score+"/100. This score reflects your own answers.",...r.dimensions.filter(d=>d.score!==null).map(d=>d.name+": "+d.score+"/100. "+d.action)]);
   section("90-day action plan",[
     r.week?"Days 1-7. "+r.week.title+". Compare this week with the previous one. Record "+lower(r.week.base)+" and "+lower(r.week.measure)+" for each period.":"Days 1-7. Record enquiry sources, sales outcomes and capacity.",
     "Days 8-30. "+r.dimensions[0].action+" Track the result each week.",
     "Days 31-60. "+r.dimensions[1].action+" Compare the results with the first month before expanding.",
     "Days 61-90. "+r.dimensions[2].action+" Review enquiries, sales, delivery workload and costs. Continue the changes that demonstrate value."
   ]);
   const supplied=r.baseline.filter(s=>!s.includes("not available")&&!s.includes("incomplete"));
   section("Measuring success",[
    "Keep a simple weekly record of "+r.metrics[0]+", "+r.metrics[1]+" and "+r.metrics[2]+". Also record where enquiries come from and the time or money spent winning and serving customers.",
    ...r.goalGuidance.map(g=>g.goal+": "+g.metric),
    ...supplied,
    ...(supplied.length===0?["No comparable financial or conversion figures were supplied, so there is no reliable revenue, conversion or return-on-investment estimate. Record 30 days of actual results before setting numerical targets."]:[])
   ]);
   section("Important safeguards",[r.governance,"The recommendations are based on your answers and any observed website evidence. They are a starting point for implementation, not a guarantee of sales or an independent business audit."]);
   const agentTeams={
     customers:["Marketing, Research, Creative and Sales Intelligence","Research the target audience and competing offers; prioritise discoverability; prepare useful content and campaign drafts; qualify and measure enquiries through authorised workflows."],
     sales:["Sales, Marketing, Customer and Engineering Intelligence","Review the enquiry-to-sale path; identify friction and handoff gaps; prepare response and conversion experiments; verify results against comparable outcomes."],
     content:["Creative, Marketing, Research and Governance Intelligence","Develop a brand-aligned editorial plan; research and verify claims; prepare channel-specific creative assets; review performance before iterating."],
     operations:["Operations, Engineering, Customer and Governance Intelligence","Map repetitive tasks and service handoffs; identify appropriate integrations; test bounded automation with oversight; monitor exceptions, time and quality."],
     profit:["Financial, Sales, Operations and Executive Intelligence","Compare actual contribution, acquisition and delivery costs; identify inefficient work; propose budget and offer experiments for review; measure commercial results."],
     retention:["Customer, Sales, Creative and Research Intelligence","Review repeat outcomes and service feedback; identify retention opportunities; prepare useful follow-up and educational drafts; measure repeat business with consent."]
   };
   section("Your coordinated AI growth workforce",[
     "VAYRAI's workforce architecture comprises 100 specialist agent roles across 10 intelligence departments, coordinated through executive planning. For "+r.business+", the proposed deployment focuses on your selected goals, not a requirement to activate every role or run every tool.",
     "Executive Intelligence (8 roles) sets measurable objectives, assigns priorities and reconciles departmental recommendations. Research Intelligence (10) gathers and verifies evidence. Marketing Intelligence (15) develops acquisition and channel strategies. Creative Intelligence (10) prepares brand-aligned content and creative work.",
     "Sales Intelligence (12) reviews lead qualification, pipeline and conversion. Customer Intelligence (10) supports onboarding, service and retention. Financial Intelligence (8) reviews costs, revenue and contribution. Operations Intelligence (12) coordinates tasks, capacity and workflow improvements.",
     "Engineering Intelligence (8) reviews reliability, integrations and technical quality. Governance Intelligence (7) monitors privacy, permission boundaries, quality and escalation. These teams share approved objectives and evidence within the relevant business workspace.",
     ...r.selected.goal.map((key,i)=>r.goalGuidance[i].goal+" | Lead departments: "+agentTeams[key][0]+". "+agentTeams[key][1]+" Success measure: "+r.goalGuidance[i].metric),
     ...(r.additional?["Your additional requirements can be translated into reviewed departmental missions. "+(r.extraGuidance.length?"Use the specific recommendations in Additional business context to scope the work.":"Confirm scope, target outcomes and evidence needs before assigning work.")]:[]),
     "Scale and market approach: "+r.sizeAdvice+" "+r.reach
   ]);
   section("How the departments work together",[
     "1. Align: Review your assessment, confirm baseline measures, desired targets, available resources and authorised data sources. Executive Intelligence creates an ordered work plan with ownership and success criteria.",
     "2. Research and prepare: Research and Marketing share evidence with Sales and Creative; Operations and Engineering identify dependencies, delivery capacity and feasible integrations; Financial Intelligence checks commercial assumptions.",
     "3. Coordinate and execute: Eligible, enabled internal missions may be queued and processed without repeated prompts. Agents prepare research, drafts, analyses and recommended actions, with supported recurring workflows operating within configured quotas, permissions and review gates.",
     "4. Review and improve: Customer, Sales and Financial Intelligence compare available results with the agreed baseline. Governance checks evidence and risk; Executive Intelligence reprioritises the next work cycle based on measured progress and blockers.",
     "External publishing, new spending, sensitive data access and irreversible changes require the appropriate permissions and approvals. Individual agent capabilities, external integrations, execution frequency and model availability depend on the enabled service configuration. No result or target is guaranteed."
   ]);
   section("Daily progress reporting and accountability",[
     "Professional reporting experience for "+r.business+": after workspace activation, import and review this assessment, agree targets, connect authorised sources and review your reporting preferences and registered account email.",
     "The daily executive digest is designed to consolidate completed work by department, work in progress, next priorities, measurable KPI changes against baseline, evidence gaps, blockers and decisions requiring your approval. Where no reliable data is available, it should state that rather than estimate results.",
     ...r.goalGuidance.map(g=>"Your reporting focus - "+g.goal+": "+g.metric),
     "Delivery: a secure executive summary in Autonomous Growth Director and a daily email to your registered account address from 18:00 South African time (16:00 UTC), subject to enabled services and reporting preferences. Sensitive performance values remain in the private workspace. Email acceptance is not proof of inbox delivery.",
     "Availability: this complimentary assessment is an immediate downloadable PDF, not an enrolment in ongoing reporting. Ongoing autonomous work and daily reporting are Professional workspace features, subject to active entitlement, configuration, data availability and operating permissions. You can pause reporting in your workspace. No daily email is initiated by completing this assessment."
   ]);
   section("How VAYRAI can support you",["VAYRAI Professional (USD 300 per month) can help turn this plan into reviewed campaign drafts, research, planning and supported workflows. Activate your workspace, review the assessment and confirm the first measurable missions. Third-party connections and publishing require separate authorisation. Start with the three priorities above and assess the value delivered before expanding."]);
   return {business:r.business,website:plain(a.website),industry:r.industry,date:new Date().toISOString().slice(0,10),sections};
 }
 function asText(r){return ["VAYRAI | AI-powered business growth","Business growth report: "+r.business,r.website,r.date,...r.sections.flatMap(s=>["",s.title,...s.paragraphs])].join("\n");}
 const esc=s=>ascii(s).replace(/\\/g,"\\\\").replace(/\(/g,"\\(").replace(/\)/g,"\\)");
 function width(s,size,bold=false){let units=0;for(const c of ascii(s))units+=("ilI.,:;!'|".includes(c)?0.29:"MW@%".includes(c)?0.9:" ".includes(c)?0.28:0.58);return units*size*(bold?1.035:1);}
 function wrap(s,max,size,bold=false){const lines=[];let line="";for(const word of ascii(s).split(/\s+/)){if(!word)continue;let part=word;while(width(part,size,bold)>max){let n=1;while(n<part.length&&width(part.slice(0,n+1),size,bold)<=max)n++;if(line){lines.push(line);line="";}lines.push(part.slice(0,n));part=part.slice(n);}const candidate=line?line+" "+part:part;if(width(candidate,size,bold)>max&&line){lines.push(line);line=part;}else line=candidate;}if(line)lines.push(line);return lines;}
 function buildPDF(r,logo){
   const pages=[];let ops=[],y=0;const W=595,H=842,M=54,R=W-M;
   const navy="0.024 0.075 0.133",navy2="0.041 0.13 0.21",teal="0.015 0.43 0.47",cyan="0.08 0.83 0.85",ink="0.09 0.15 0.22",muted="0.30 0.39 0.47",white="1 1 1",pale="0.94 0.97 0.98";
   const text=(s,x,yy,size=11.5,bold=false,col=ink)=>ops.push("BT "+col+" rg /"+(bold?"F2":"F1")+" "+size+" Tf 1 0 0 1 "+x+" "+yy+" Tm ("+esc(s)+") Tj ET");
   const rect=(x,yy,w,h,col)=>ops.push(col+" rg "+x+" "+yy+" "+w+" "+h+" re f");
   const stroke=(x,yy,w,h,col,weight=1)=>ops.push(col+" RG "+weight+" w "+x+" "+yy+" "+w+" "+h+" re S");
   const line=(x1,y1,x2,y2,col,weight=1)=>ops.push(col+" RG "+weight+" w "+x1+" "+y1+" m "+x2+" "+y2+" l S");
   function logoAt(x,yy,maxW,maxH){if(!logo)return false;const scale=Math.min(maxW/logo.width,maxH/logo.height),w=logo.width*scale,h=logo.height*scale;ops.push("q "+w.toFixed(2)+" 0 0 "+h.toFixed(2)+" "+x+" "+(yy+(maxH-h)/2).toFixed(2)+" cm /Im1 Do Q");return true;}
   function orbit(cx,cy,rx,ry,col){const k=.55228475;ops.push(col+" RG 0.8 w "+(cx+rx)+" "+cy+" m "+(cx+rx)+" "+(cy+k*ry)+" "+(cx+k*rx)+" "+(cy+ry)+" "+cx+" "+(cy+ry)+" c "+(cx-k*rx)+" "+(cy+ry)+" "+(cx-rx)+" "+(cy+k*ry)+" "+(cx-rx)+" "+cy+" c "+(cx-rx)+" "+(cy-k*ry)+" "+(cx-k*rx)+" "+(cy-ry)+" "+cx+" "+(cy-ry)+" c "+(cx+k*rx)+" "+(cy-ry)+" "+(cx+rx)+" "+(cy-k*ry)+" "+(cx+rx)+" "+cy+" c S");}
   function cover(){
     ops=[];rect(0,0,W,H,navy);rect(0,0,W,12,teal);stroke(23,23,549,796,"0.16 0.32 0.40",.8);stroke(31,31,533,780,"0.08 0.21 0.29",.6);
     for(let i=0;i<5;i++)orbit(460,688,42+i*17,29+i*13,"0.07 0.23 0.31");
     line(54,609,541,609,cyan,1.6);rect(54,606,76,5,cyan);
     if(!logoAt(54,650,225,125)){text("VAYRAI",54,727,32,true,white);text("AI-powered business growth",54,701,12,false,"0.76 0.90 0.93");}
     text(r.example?"FICTIONAL SAMPLE   /   ILLUSTRATIVE FIGURES":"COMPLIMENTARY BUSINESS ASSESSMENT",54,571,10,true,cyan);
     text("Business",54,519,46,true,white);text("growth report",54,466,46,true,white);
     text("Strategy  /  Visibility  /  Execution",54,426,15,false,"0.77 0.88 0.93");
     rect(54,155,487,230,navy2);stroke(54,155,487,230,"0.13 0.40 0.46",1);rect(54,155,4,230,cyan);
     text("PREPARED FOR",72,355,10,true,cyan);
     let nameSize=24,metaSize=11.5;
     const meta=[r.industry,r.website].filter(Boolean).join("  |  ");
     let names=wrap(r.business,451,nameSize,true),details=wrap(meta,451,metaSize);
     while(names.length*(nameSize+5)+details.length*(metaSize+3.5)>125&&nameSize>12){nameSize-=1;names=wrap(r.business,451,nameSize,true);}
     while(names.length*(nameSize+5)+details.length*(metaSize+3.5)>125&&metaSize>9){metaSize-=.5;details=wrap(meta,451,metaSize);}
     let cy=325;
     for(const l of names){text(l,72,cy,nameSize,true,white);cy-=nameSize+5;}
     cy-=4;
     for(const l of details){if(cy<198){text("Full business details on the following page.",72,198,9,false,"0.78 0.90 0.94");break;}text(l,72,cy,metaSize,false,"0.78 0.90 0.94");cy-=metaSize+3.5;}
     text("ASSESSMENT DATE  /  "+r.date,72,175,10,true,"0.78 0.90 0.94");
     text(r.example?"Build a plan for your own business at www.vayrai.com/assessment":"A practical, personalised roadmap for business growth.",54,111,12,false,"0.78 0.90 0.94");
     text("AI-powered business growth",54,56,10,true,white);text(r.example?"Get your free assessment >":"www.vayrai.com",r.example?402:440,56,10,false,"0.78 0.90 0.94");
     pages.push(ops.join("\n"));
   }
   function start(){
     ops=[];rect(0,0,W,H,white);stroke(24,24,547,794,"0.76 0.84 0.87",.75);
     rect(24,746,547,72,navy);rect(24,743,547,3,teal);
     if(!logoAt(M,753,142,57)){text("VAYRAI",M,785,21,true,white);text("AI-powered business growth",M,766,9,false,"0.78 0.90 0.94");}
     text("BUSINESS GROWTH REPORT",321,788,11,true,white);text(r.example?"Fictional sample":"Complimentary assessment",321,770,10,false,"0.76 0.89 0.92");
     y=718;
   }
   function finish(){
     line(M,55,R,55,"0.68 0.80 0.83",.75);rect(M,53,39,3,teal);
     text("VAYRAI  |  AI-powered business growth",M,39,9,true,muted);if(r.example)text("Get your free assessment >",310,39,10,true,teal);text("Page "+(pages.length+1),R-44,39,9,false,muted);pages.push(ops.join("\n"));
   }
   cover();
   // Keep headings with their first paragraph, then balance body content.
   const blocks=[],capacity=640,leading=16,paraGap=7,headLeading=20;
   function bodyBlock(s){const lines=wrap(s,R-M-12,11.5);return {height:lines.length*leading+paraGap,draw:()=>{for(const l of lines){text(l,M+6,y);y-=leading;}y-=paraGap;}};}
   function headBlock(s,index){const lines=wrap(s,R-M-68,14,true),h=lines.length*headLeading+18;return {height:h+8,draw:()=>{const top=y+11;rect(M,top-h,R-M,h,pale);rect(M,top-h,4,h,teal);text(String(index+1).padStart(2,"0"),M+12,top-21,11,true,teal);let hy=top-22;for(const l of lines){text(l,M+43,hy,14,true,navy);hy-=headLeading;}y-=h+8;}};}
   function group(parts){return {height:parts.reduce((n,b)=>n+b.height,0),draw:()=>parts.forEach(b=>b.draw())};}
   blocks.push(bodyBlock([r.business,r.industry,r.website,r.date].filter(Boolean).join("  |  ")));
   for(const [index,s] of r.sections.entries()){const parts=s.paragraphs.map(bodyBlock);blocks.push(group([headBlock(s.title,index),...(parts.length?[parts.shift()]:[])]),...parts);}
   if(blocks.some(b=>b.height>capacity))throw Error("Report section too large");
   let count=1,used=0;for(const b of blocks){if(used+b.height>capacity){count++;used=0;}used+=b.height;}
   const total=blocks.reduce((n,b)=>n+b.height,0),target=total/count;
   const memo=new Map();
   function plan(i,left){
     if(i===blocks.length)return left===0?{cost:0,ends:[]}:null;
     if(left===0)return null;
     const key=i+":"+left;if(memo.has(key))return memo.get(key);
     let best=null,h=0;
     for(let j=i;j<blocks.length;j++){h+=blocks[j].height;if(h>capacity)break;
       const rest=plan(j+1,left-1);if(!rest)continue;
       const cost=(h-target)**2+rest.cost;
       if(!best||cost<best.cost)best={cost,ends:[j+1,...rest.ends]};
     }memo.set(key,best);return best;
   }
   const layout=plan(0,count);if(!layout)throw Error("PDF pagination failed");
   let begin=0;for(const end of layout.ends){start();for(let i=begin;i<end;i++)blocks[i].draw();finish();begin=end;}
   const objs=[];const add=x=>{objs.push(x);return objs.length;};const stream=(data,extra="")=>"<< /Length "+data.length+" "+extra+" >>\nstream\n"+data+"\nendstream";
   const catalog=add(""),pageTree=add(""),f1=add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),f2=add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");
   const img=logo?add(stream(logo.binary,"/Type /XObject /Subtype /Image /Width "+logo.width+" /Height "+logo.height+" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode")):null;
   const refs=[];for(const p of pages){
     const c=add(stream(p));
     // Only fixed first-party URLs. Never include a report or client detail in a link.
     const area=refs.length?"307 35 465 52":"398 51 548 70";
     const annotation=r.example?add("<< /Type /Annot /Subtype /Link /Border [0 0 0] /Rect ["+area+"] /A << /S /URI /URI (https://www.vayrai.com/assessment) >> >>"):null;
     const links=annotation?" /Annots ["+annotation+" 0 R]":"";
     refs.push(add("<< /Type /Page /Parent "+pageTree+" 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 "+f1+" 0 R /F2 "+f2+" 0 R >> "+(img?"/XObject << /Im1 "+img+" 0 R >>":"")+" >> /Contents "+c+" 0 R"+links+" >>"));}
   objs[catalog-1]="<< /Type /Catalog /Pages "+pageTree+" 0 R >>";objs[pageTree-1]="<< /Type /Pages /Count "+refs.length+" /Kids ["+refs.map(i=>i+" 0 R").join(" ")+"] >>";
   let out="%PDF-1.4\n%\xE2\xE3\xCF\xD3\n";const offsets=[0];for(let i=0;i<objs.length;i++){offsets.push(out.length);out+=(i+1)+" 0 obj\n"+objs[i]+"\nendobj\n";}
   const pos=out.length;out+="xref\n0 "+offsets.length+"\n0000000000 65535 f \n"+offsets.slice(1).map(o=>String(o).padStart(10,"0")+" 00000 n \n").join("")+"trailer\n<< /Size "+offsets.length+" /Root "+catalog+" 0 R >>\nstartxref\n"+pos+"\n%%EOF\n";
   return Uint8Array.from(out,c=>c.charCodeAt(0)&255);
 }
 async function loadLogo(){try{const image=new Image();image.src="/static/vayrai-official-brand.webp";await image.decode();const canvas=document.createElement("canvas");const scale=Math.min(1,450/image.width);canvas.width=Math.max(1,Math.round(image.width*scale));canvas.height=Math.max(1,Math.round(image.height*scale));const ctx=canvas.getContext("2d");ctx.fillStyle="#061322";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);return {width:canvas.width,height:canvas.height,binary:atob(canvas.toDataURL("image/jpeg",0.87).split(",")[1])};}catch(e){return null;}}
 async function download(r){const bytes=buildPDF(r,await loadLogo());const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));const a=document.createElement("a");a.href=url;a.download="VAYRAI-"+ascii(r.business).replace(/[^A-Za-z0-9]+/g,"-").slice(0,70)+"-Growth-Report.pdf";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 const api={compose,asText,buildPDF,download};if(typeof module!=="undefined")module.exports=api;else root.VayraiAssessmentPDF=api;
})(typeof window!=="undefined"?window:globalThis);
