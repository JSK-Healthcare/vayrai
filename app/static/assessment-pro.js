"use strict";
(()=>{
 const profiles={
 retail:["Retail & e-commerce","product pages and stock","orders","product/category conversion","repeat orders","stock availability and fulfilment","Show accurate product details, delivery costs and availability on your highest-interest product pages.","Compare contribution after fulfilment, returns and payment fees.","Test a product bundle or landing page against a comparable product group.","Shopping/search, product education and consented repeat-purchase email","Do not invent reviews, stock levels or product claims."],
 professional:["Professional services","service packages and case evidence","qualified consultations","enquiry-to-consultation rate","retained clients","proposal handoffs","Create one clear service-specific landing page, including scope and an enquiry next step.","Track proposal acceptance and time spent delivering each engagement.","Test a shorter qualification form and an accurate proposal checklist.","Industry education, referral partners and professional networks","Respect client confidentiality and professional advertising rules."],
 clinic:["Medical, dental & allied health (patient-facing practices)","verified service information and appointment access","appointments","enquiry-to-booking rate","appropriate follow-up attendance","appointment scheduling and administrative triage","Publish accurate service, practice hours and booking information; improve reception response times.","Measure appointment capacity and administrative time rather than promising clinical outcomes.","Test a non-clinical appointment acknowledgement with staff review.","Local search, verified practice information and educational content","Do not submit patient information, use clinical targeting, promise outcomes or automate clinical decisions."],
 healthsupplier:["Healthcare technology, medical devices & suppliers","product specifications, software demonstrations and procurement information","qualified buyer enquiries","enquiry-to-demo or quote conversion","renewals or repeat orders","sales, implementation and support handoffs","Separate software and device offers into clear pages, with intended users, verified specifications and a way to request a demo or quote.","Measure cost and contribution per software account or device order, including installation, training and support.","Test a focused demo or quote request for one buyer group, such as practice managers or hospital procurement teams.","Search-led product education, professional networks, industry partners and permission-based follow-up","Verify medical device and software claims and applicable approvals; never collect patient records in a marketing form."],
 wellness:["Wellness, beauty & personal care","service menu and booking access","bookings","enquiry-to-booking rate","repeat bookings","booking reminders and cancellations","Clarify service duration, prices where appropriate, and booking instructions.","Compare time, consumables and contribution per appointment.","Test a booking reminder or service FAQ using consented communications.","Local discovery, visual service education and opt-in client updates","Verify treatment claims and obtain permission for client imagery."],
 restaurant:["Restaurants, cafés & catering","menu, opening hours and ordering","orders or reservations","enquiry-to-order rate","repeat visits","reservation and order handoffs","Make menu, dietary information, hours and ordering links accurate on mobile.","Compare ingredient, labour and delivery costs by menu item.","Test one profitable menu feature or reservation call to action.","Local search, menu content and opt-in event updates","Verify allergen information and avoid fabricated reviews."],
 accommodation:["Hotels, tourism & accommodation","availability, room details and booking terms","bookings","enquiry-to-booking rate","repeat stays","reservation communication","Clarify room features, location, cancellation terms and direct booking flow.","Track net booking contribution after commissions and variable costs.","Test a direct-booking information page for one room or travel segment.","Travel discovery, local guides and consented guest updates","Do not promise availability or publish guest details."],
 trades:["Home services, construction & trades","service area, quote scope and response","quote requests","quote-to-job conversion","repeat maintenance jobs","quote and dispatch workflows","Create service-area and job-type pages with a short quote form.","Measure travel, labour, materials and quote acceptance by job type.","Test structured quote intake with human scheduling approval.","Local search, project education and referrals","Avoid unverified licences, guarantees and project imagery."],
 realestate:["Real estate & property","listing accuracy and viewing arrangements","qualified viewing enquiries","enquiry-to-viewing rate","repeat and referral clients","viewing and lead handoffs","Keep listings, prices and availability current; qualify enquiries by stated requirements.","Track time to qualified viewing and contribution by service category.","Test a property FAQ and standard viewing-request workflow.","Local market education, listings and consented updates","Avoid discriminatory targeting, misleading listings or personal financial data."],
 automotive:["Automotive sales & repair","service scope, quote and availability","service bookings or qualified leads","enquiry-to-booking rate","repeat service bookings","quote and workshop scheduling","Show accurate service options, parts limitations and contact details.","Compare labour, parts and repeat-work contribution.","Test a service-request form for one high-volume service.","Local discovery, vehicle-care education and consented reminders","Avoid unverified safety claims and promises about stock or repairs."],
 manufacturing:["Manufacturing & wholesale","specifications, minimum orders and lead times","qualified RFQs","RFQ-to-order conversion","repeat purchase orders","quotation and production handoffs","Create specification and enquiry pages for your best-fit product category.","Measure order contribution, capacity and lead time by product family.","Test a structured RFQ intake with engineering or sales review.","Industry directories, trade networks and product documentation","Keep technical claims and lead times verified; protect proprietary data."],
 technology:["Software, SaaS & IT","use cases, demonstrations and onboarding","qualified trials or demos","demo-to-paid conversion","retained accounts","onboarding and support handoffs","Publish a use-case page with an accurate product demonstration and next step.","Track acquisition cost, onboarding time and retained contribution.","Test a shorter demonstration or activation checklist.","Search-led tutorials, professional networks and opt-in product education","Avoid unsupported performance claims and protect security credentials."],
 education:["Education, training & coaching","course suitability and enrolment","enrolments","enquiry-to-enrolment rate","course completion","enrolment and learner support","Clarify curriculum, eligibility, delivery dates and enrolment process.","Compare delivery hours, learner support and contribution per cohort.","Test a sample lesson or course FAQ with clear prerequisites.","Educational resources, referrals and consented programme updates","Protect minors and learner data; avoid guaranteed qualifications or jobs."],
 finance:["Financial, insurance & accounting services","verified scope and appointment access","qualified consultations","enquiry-to-consultation rate","retained engagements","document intake and administrative workflows","Clarify services, eligibility and appointment process using approved content.","Track administrative time and engagement contribution.","Test a non-sensitive enquiry checklist with professional review.","Professional education, referrals and permitted search channels","Do not automate regulated advice or collect financial identifiers in marketing tools."],
 logistics:["Logistics, transport & distribution","coverage, service levels and quote requests","qualified shipment enquiries","quote-to-booking rate","repeat shipments","dispatch and status communication","Explain routes, coverage and service constraints; improve quote intake.","Track cost per shipment, delivery exceptions and route contribution.","Test a structured quote form for one route or service.","B2B search, industry partnerships and consented customer updates","Do not promise delivery times without operational evidence."],
 nonprofit:["Nonprofit, community & membership","programme information and participation","qualified sign-ups","enquiry-to-participation rate","renewed memberships","volunteer and programme handoffs","Explain programme eligibility, impact evidence and ways to participate.","Track resource cost and verified programme outcomes rather than profit alone.","Test a simpler programme or membership sign-up flow.","Community partnerships, educational content and consented updates","Protect beneficiary privacy and distinguish donations from commercial revenue."],
 other:["Other / mixed business","offer clarity and customer journey","qualified outcomes","enquiry-to-outcome rate","repeat business","service delivery handoffs","Describe the core offer, ideal customer and a measurable next action.","Record actual contribution or programme cost per outcome.","Test one low-risk workflow with a clear baseline.","Customer education, relevant discovery channels and permission-based follow-up","Verify claims and respect customer consent and sector-specific requirements."]
 };
 const choices={
 goal:{customers:"Attract more qualified customers",sales:"Improve conversion",content:"Improve marketing content",operations:"Reduce manual work",profit:"Improve profitability",retention:"Retain more customers"},
 model:{b2c:"Consumers",b2b:"Businesses",mixed:"Both businesses and consumers",community:"Members / community"},
 market:{local:"Local or regional",national:"National",international:"International"},
 stage:{launch:"Pre-launch / new business",early:"Early trading",established:"Established",scale:"Scaling"},
 size:{solo:"Owner only",small:"2–10 people",medium:"11–50 people",large:"51–250 people",enterprise:"251–1,000 people",global:"1,001+ people"},
 channel:{none:"No consistent channel",search:"Search / local discovery",social:"Social media",referral:"Referrals / partnerships",marketplace:"Marketplaces / directories",email:"Opt-in email",paid:"Paid advertising",mixed:"Multiple channels"},
 visibility:{low:"Hard to find / inconsistent information",some:"Visible but not measured",strong:"Accurate, measured presence"},
 followup:{manual:"Untracked or inconsistent",partial:"Tracked, some manual handoffs",organized:"Assigned, measured, reliable"},
 content:{rare:"Infrequent / no plan",sometimes:"Some content, inconsistent results",regular:"Consistent, reviewed and measured"},
 operations:{manual:"Mostly repetitive manual work",some:"Some documented workflows",strong:"Documented, measured and monitored"},
 retention:{low:"No repeat-customer process",some:"Occasional follow-up",strong:"Measured, permission-based retention"},
 financial:{low:"Costs or contribution not tracked",some:"Some sales and cost data",strong:"Reconciled sales, costs and contribution"},
 data:{low:"No reliable baseline",some:"Partial measurement",strong:"Reliable outcome and source tracking"},
 bottleneck:{demand:"Not enough qualified enquiries",conversion:"Enquiries do not convert",capacity:"Delivery capacity / scheduling",margin:"Weak contribution or rising costs",retention:"Customers do not return",unclear:"Not yet known"},
 constraint:{time:"Limited team time",budget:"Limited marketing budget",skills:"Limited marketing or technical skills",capacity:"Limited delivery capacity",compliance:"Compliance / approval requirements",none:"No major constraint known"},
 industryFocus:{offer:"Offer information and discoverability",intake:"Enquiry / booking intake",delivery:"Delivery and handoffs",repeat:"Repeat customer process",unknown:"Not sure yet"}
 };
 const goalPlans={
 customers:["Qualified demand","Improve discoverability and offer relevance before increasing spend.","Record qualified enquiries and their source each week.","Compare one clear acquisition channel to your current baseline."],
 sales:["Conversion","Make the next step clear and assign responsibility for every eligible enquiry.","Measure the share of comparable enquiries that become the desired outcome.","Review a small sample of lost enquiries without collecting unnecessary personal information."],
 content:["Content effectiveness","Publish a useful answer to a question your customers actually ask.","Track useful enquiries attributable to reviewed content, not just impressions.","Develop one educational asset and adapt it for your strongest channel."],
 operations:["Operational efficiency","Document one repetitive administrative process and its exceptions.","Measure minutes per task, error rate and completion time.","Test a small workflow with staff oversight before broader automation."],
 profit:["Profitability","Prioritise positive contribution and reliable delivery over raw lead volume.","Compare contribution per completed outcome after variable costs.","Test one offer or process change without changing prices automatically."],
 retention:["Retention","Improve service follow-through and permission-based repeat engagement.","Track repeat outcomes and reasons for cancellation or non-return.","Use appropriate service reminders; keep promotional consent separate."]
 };
 const levels={visibility:["low","some","strong"],followup:["manual","partial","organized"],content:["rare","sometimes","regular"],operations:["manual","some","strong"],retention:["low","some","strong"],financial:["low","some","strong"],data:["low","some","strong"]};
 const names={visibility:"Visibility and offer clarity",followup:"Enquiry and conversion",content:"Marketing content",operations:"Delivery efficiency",retention:"Customer retention",financial:"Commercial economics",data:"Measurement and evidence"};
 const numeric=["enquiries","outcomes","revenue","variableCost","marketingSpend","hours"];
 function safe(a,k){return typeof a[k]==="string"?a[k].trim().slice(0,120):"";}
 const essential=["model","goal","channel","bottleneck"];
 const multiKeys=["goal","bottleneck","channel","constraint","industryFocus"];
 const exclusiveKeys={channel:"none",bottleneck:"unclear",constraint:"none",industryFocus:"unknown"};
 function selections(a,k){const raw=Array.isArray(a[k])?a[k]:a[k]?[a[k]]:[];if(raw.some(v=>typeof v!=="string"||!Object.hasOwn(choices[k],v)))throw Error("Review selected answers.");const values=[...new Set(raw)];if(values.length>1&&values.includes(exclusiveKeys[k]))throw Error("Select either the unsure/none answer or specific answers, not both.");return values;}
 const labels=(k,vs)=>vs.map(v=>choices[k][v]).join("; ");
 function customPlan(note,offer,location){
 const rules=[
 [/seo|search ranking|google|discoverab|website traffic/i,"Search visibility: Audit search intent, indexability and landing pages for "+offer+" in "+location+"; measure qualified search enquiries."],
 [/social media|instagram|facebook|tiktok|linkedin|content|brand awareness/i,"Content and social visibility: Identify relevant channels, prepare reviewed content and measure attributable enquiries."],
 [/e.commerce|shopify|online store|checkout|cart/i,"Online sales: Review product information, checkout friction, fulfilment and conversion."],
 [/automat|manual|workflow|crm|integration/i,"Workflow and integration: Map the requested workflow, confirm permissions and pilot one reversible integration with oversight."],
 [/international|export|new market|expan|global|overseas/i,"Market expansion: Validate demand, delivery, language, currency, compliance and economics in one target market."],
 [/budget|cost|profit|margin|revenue|pricing/i,"Before spending more, subtract variable costs from the revenue on each sale. Record what remains to cover overheads and profit."],
 [/lead|enquir|conversion|sales|customer acquisition/i,"Customer acquisition: Define a qualified lead for "+offer+" and test a measurable enquiry-to-sale path."],
 [/retain|retention|repeat|loyalty|churn/i,"Customer retention: Measure repeat outcomes and cancellation reasons; test permission-based follow-up."],
 [/staff|team|hiring|capacity|recruit/i,"Team capacity: Identify an accountable owner, resources and handoff risks before implementing."],
 [/competitor|competition|market research/i,"Competitive research: Compare publicly observable offers and customer journeys; verify assumptions separately."]
 ];return rules.filter(([pattern])=>pattern.test(note)).map(([,action])=>action);
 }
 // Use the highest-ranked need. Only comparable, user-supplied counts enter the example.
 function firstWeek(a,first,n){
   const offer=safe(a,"offer");
   const plans={
     followup:["Follow up on every enquiry","Review the last seven days of enquiries about "+offer+". Count how many received a reply within one business day.","Give each new enquiry one owner, a reply deadline and a next step. Review overdue replies each afternoon.","Compare the share answered within one business day. Track sales separately over the usual buying cycle.","New enquiries","Replies within one business day"],
     visibility:["Make one offer easier to find","Choose one page or listing for "+offer+". Record its visits and qualified enquiries over the last seven days.","Change just the first sentence to explain who the offer helps. Make the next step easy to find.","Compare qualified enquiries per 100 visits from the same source. Note any change in traffic mix.","Visits from this source","Qualified enquiries"],
     content:["Answer a real buying question","List three questions prospects asked about "+offer+". Pick the one that most often delays a decision.","Draft one short answer with a concrete example and one next step. Check each claim before sharing.","Compare relevant replies with a similar item on the same channel. Record reach separately.","Views","Relevant replies"],
     operations:["Remove one repeated task","Choose a recurring step in delivering "+offer+". Time three recent cases and note any errors.","Try a checklist for the same step on comparable work. Keep a person responsible for exceptions.","Compare minutes per case and error counts. Keep the checklist only if quality holds.","Cases handled","Minutes spent"],
     retention:["Improve the handover after delivery","Review recent deliveries of "+offer+". Count how often customers received clear next steps.","Add a short handover checklist to the normal service process. Respect each customer's contact preferences.","Compare completed handovers per delivery. Check repeat purchases later over the normal renewal period.","Deliveries","Completed handovers"],
     financial:["Check what each sale contributes","Choose one offer and record sales revenue and direct delivery costs for the last full week.","Log variable costs for the same offer this week, including fulfilment and payment fees. Use one currency.","Subtract direct costs from revenue for each week. Account for volume changes before deciding what to keep.","Revenue","Variable costs"],
     data:["Find out where enquiries come from","Count enquiries from the last full week with a known source.","For every new enquiry, record a source category and next step. Leave unknown sources marked unknown.","Compare the share with a recorded source. Identify the channel worth checking next.","Enquiries","Known sources"]
   };
   const [title,day1,test,review,base,measure]=plans[first.key];
   let scenario="";
   if(first.key==="followup" && n.enquiries>0 && n.outcomes!==null && n.outcomes<n.enquiries){
     const pct=v=>(100*v/n.enquiries).toFixed(2).replace(/\.?0+$/,"")+"%";
     const from=pct(n.outcomes),to=pct(n.outcomes+1);
     if(from!==to)scenario="Over the last 30 days, "+n.outcomes+" of "+n.enquiries+" enquiries converted ("+from+"). One more conversion at the same volume would mean "+(n.outcomes+1)+" of "+n.enquiries+" ("+to+"). This example is not a forecast.";
   }
   return {title,day1,test,review,base,measure,scenario};
 }
 function breakEven(value){
   const m=/^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(String(value).trim());
   if(!m)return null;
   const cents=Number(m[1])*100+Number((m[2]||"").padEnd(2,"0"));
   return cents>0?Math.ceil(30000/cents):null;
 }
 function build(a){
   a={...a};
   if(!Object.hasOwn(profiles,a.industry))throw Error("Choose an industry.");
   const selected=Object.fromEntries(multiKeys.map(k=>[k,selections(a,k)]));
   for(const k of essential)if(multiKeys.includes(k)?!selected[k].length:!Object.hasOwn(choices[k],a[k]))throw Error("Complete the essential questions and select at least one answer in each required group.");
   for(const k of Object.keys(choices))if(!multiKeys.includes(k)&&a[k]!==undefined&&a[k]!==null&&a[k]!==""&&!Object.hasOwn(choices[k],a[k]))throw Error("Review optional selections.");
   const additional=typeof a.additional==="string"?a.additional.trim().slice(0,1500).replace(/\s+/g," "):"";
   const name=safe(a,"business"); if(!name)throw Error("Enter your business name.");
   const offer=safe(a,"offer");if(!offer)throw Error("Describe your product or service.");
   const location=safe(a,"location")||choices.market[a.market]||"Market not specified";
   const n={};for(const k of numeric){const value=a[k]; if(value===""||value===null||value===undefined){n[k]=null;continue;}const v=Number(value);if(!Number.isFinite(v)||v<0||v>1e12||(["enquiries","outcomes"].includes(k)&&!Number.isInteger(v)))throw Error("Use valid non-negative baseline figures.");n[k]=v;}
   if(n.enquiries!==null&&n.outcomes!==null&&n.outcomes>n.enquiries)throw Error("Completed outcomes cannot exceed comparable enquiries for this period. Leave these fields blank if they are not comparable.");
   const currency=["USD","ZAR","EUR","GBP","AUD","CAD","INR","OTHER"].includes(a.currency)?a.currency:"OTHER";
   const unit=currency==="OTHER"?"local currency":currency;
   // Patient-facing practices and business-to-business healthcare vendors need different advice.
   const supplier=a.industry==="clinic"&&a.model==="b2b"&&/\b(software|devices?|equipment|suppl(?:y|ier|ies)|distribut(?:ion|or)|technology|systems?|saas)\b/i.test(offer);
   const p=profiles[supplier?"healthsupplier":a.industry],g=goalPlans[selected.goal[0]],goalGuidance=selected.goal.map(v=>({goal:choices.goal[v],action:goalPlans[v][1],metric:goalPlans[v][2],test:goalPlans[v][3]}));
   const actions={
     visibility:[p[6],"Audit the accuracy and next-step clarity of "+offer+" across "+labels("channel",selected.channel).toLowerCase()+".","Compare qualified demand by source and maintain accurate offer information."],
     followup:[supplier||a.industry==="healthsupplier"?"Keep buyer enquiries in one place, assign someone to follow up, and record which enquiries lead to a demonstration, quotation or sale.":"Keep all customer enquiries in one place, assign someone to respond and record the outcome.","Standardise handoff, response and next-step templates for "+offer+".","Review "+p[3]+" weekly and investigate genuine lost opportunities."],
     content:["Write one useful FAQ about "+offer+" and review every claim.","Create a four-week editorial calendar for "+offer+"; repurpose one reviewed asset.","Compare qualified outcomes from content; stop low-value repetitive posts."],
     operations:["Map "+p[5]+" and test one low-risk administrative handoff.","Record exceptions and test one documented workflow with a staff reviewer.","Monitor time saved, errors and exception recovery before scaling."],
     retention:["Define a consent-aware service follow-through process for "+p[4]+".","Review repeat outcomes and missed follow-ups; separate service reminders from marketing.","Segment repeat outcomes by service category and test one appropriate retention improvement."],
     financial:[p[7],"Compare contribution for "+offer+" and its acquisition and delivery costs.","Reconcile contribution, fixed costs, refunds and taxes before expanding paid acquisition."],
     data:["Record a comparable 30-day baseline for "+p[2]+" and "+p[3]+".","Standardise the definition and source of each qualified outcome.","Review cohort-level results and sample sizes; avoid attributing correlation to causation."]
   };
   const emphasis=new Set(selected.goal.map(v=>({customers:"visibility",sales:"followup",content:"content",operations:"operations",profit:"financial",retention:"retention"})[v]));
   const block=new Set(selected.bottleneck.map(v=>({demand:"visibility",conversion:"followup",capacity:"operations",margin:"financial",retention:"retention",unclear:"data"})[v]));
   const focus=new Set(selected.industryFocus.map(v=>({offer:"visibility",intake:"followup",delivery:"operations",repeat:"retention",unknown:"data"})[v]));
   const dimensions=Object.keys(levels).map(k=>{const maturity=levels[k].indexOf(a[k]);const known=maturity>=0;return {key:k,name:names[k],maturity:known?maturity:null,score:known?maturity*50:null,priority:(known?(2-maturity)*3:3)+(emphasis.has(k)?3:0)+(block.has(k)?3:0)+(focus.has(k)?2:0),action:known?actions[k][maturity]:actions[k][0]};}).sort((x,y)=>y.priority-x.priority);
   const assessed=dimensions.filter(d=>d.score!==null);
   const score=assessed.length?Math.round(assessed.reduce((sum,d)=>sum+d.score,0)/assessed.length):null;
   const coverage=assessed.length;
   const readiness=score===null?"Not scored — optional maturity answers not supplied":score+"/100 · "+(coverage===7?"":"Partial · ")+(score<40?"Foundations":score<75?"Developing":"Optimisation");
   const context=[
    [choices.stage[a.stage],choices.size[a.size],choices.model[a.model],location].filter(Boolean).join(" · "),
    "Offer: "+offer+". Primary channel: "+labels("channel",selected.channel)+".",
    "Objective: "+labels("goal",selected.goal)+". Reported bottleneck: "+labels("bottleneck",selected.bottleneck)+"."
   ];
   const constraintPlans={time:"Limit the pilot to one workflow and a short weekly review.",budget:"Use existing tools and organic channels first; keep paid spend unchanged.",skills:"Use a checklist and a supervised implementation before expanding.",capacity:"Do not stimulate more demand than the team can deliver; resolve bottlenecks first.",compliance:"Require an accountable reviewer and check applicable rules before publishing or automating.",none:"Use one small, reversible experiment before scaling."};
   const constraint=selected.constraint.map(v=>constraintPlans[v]).join(" ")||"Start with one small, reversible experiment and confirm available resources before expanding.";
   const segment={b2c:"Make the offer easy to understand, compare and purchase or book.",b2b:"Clarify decision-maker needs, qualification criteria, evidence and sales-cycle handoffs.",mixed:"Separate consumer and business paths rather than treating every enquiry alike.",community:"Clarify participation requirements and resource constraints; use outcome metrics instead of assuming profit."}[a.model];
   const reach={local:"Prioritise accurate location, service area, hours and local discovery.",national:"Check national delivery/service coverage and region-specific messaging.",international:"Localise one priority market at a time; check language, currency, availability and applicable requirements."}[a.market]||"Confirm the geographic market and service coverage before selecting an acquisition channel.";
   const phase={launch:"Test whether your offer attracts the right customers before spending heavily.",early:"Build a reliable way to turn enquiries into customers.",established:"Use your sales records to find where potential customers are being lost.",scale:"Increase spending or capacity only when your sales and delivery process works reliably."}[a.stage]||"Check available resources before expanding.";
   const baseline=[];
   const money=v=>unit+" "+v.toLocaleString("en-US",{maximumFractionDigits:2});
   if(n.enquiries!==null&&n.outcomes!==null&&n.enquiries>0)baseline.push("Observed conversion: "+(100*n.outcomes/n.enquiries).toFixed(1)+"% ("+n.outcomes+" / "+n.enquiries+" comparable enquiries; self-reported).");
   else baseline.push("Conversion baseline: not available. Record comparable enquiries and completed outcomes for 30 days.");
   if(n.revenue!==null&&n.variableCost!==null){const contribution=n.revenue-n.variableCost;baseline.push("Contribution before marketing and fixed costs: "+money(contribution)+(n.revenue>0?" ("+(100*contribution/n.revenue).toFixed(1)+"% of revenue).":".")+" This is not net profit.");if(n.marketingSpend!==null)baseline.push("Contribution after entered marketing spend: "+money(contribution-n.marketingSpend)+"; excludes unentered costs, refunds and taxes.");}
   else baseline.push("Contribution baseline: incomplete. Collect comparable revenue and variable costs before allocating budget.");
   if(n.marketingSpend!==null&&n.outcomes!==null&&n.outcomes>0)baseline.push("Marketing spend per completed outcome: "+money(n.marketingSpend/n.outcomes)+". This is not attributed customer acquisition cost.");
   if(n.hours!==null)baseline.push("Reported weekly repetitive administrative workload: "+n.hours+" hours. Measure actual time saved after a pilot.");
   const first=dimensions[0],second=dimensions[1],third=dimensions[2];
   const sizeAdvice={solo:"As an owner-only business, select one manageable pilot and avoid unsustainable workload.",small:"Choose one person to lead the test and review results each week.",medium:"Assign owners across marketing, sales and delivery; standardise handoffs.",large:"Coordinate departmental owners, budgets and a phased rollout.",enterprise:"Set business-unit owners, governance, integration review and phased deployment.",global:"Coordinate regional teams, localisation, data governance, procurement and executive review."}[a.size]||"Confirm team capacity and accountability before expanding.";
   const extraGuidance=customPlan(additional,offer,location);
   const requestedDimensions=dimensions.filter(d=>emphasis.has(d.key)||block.has(d.key)||focus.has(d.key));
   return {week:firstWeek(a,first,n),business:name,industry:p[0],context,score,coverage,readiness,level:score===null?"Not assessed":score<40?"Foundations":score<75?"Developing":"Optimisation",dimensions,selected,goalGuidance,requestedDimensions,additional,extraGuidance,sizeAdvice,reach,phase,priority:selected.goal.map(v=>goalPlans[v][0]).join("; "),summary:goalGuidance.map(v=>v.action).join(" ")+" "+phase,baseline,
    industrySpecific:[p[6],p[7],p[8],segment,reach,constraint],
    roadmap:[
      ["Days 1–7 · establish baseline",p[6]+" "+g[2]+" "+constraint],
      ["Days 8–30 · first implementation",first.name+": "+first.action+" "+p[8]],
      ["Days 31–60 · improve second bottleneck",second.name+": "+second.action+" "+g[3]],
      ["Days 61–90 · review and decide",third.name+": "+third.action+" Compare like-for-like outcomes, workload and costs against the starting baseline. Scale only if the evidence supports it."]
    ],
    metrics:[p[2]+" per comparable 30-day period",p[3],p[4]+" (where applicable)",g[2],"Review actual delivery cost and quality alongside demand."],
    channels:[p[9],selected.channel.includes("paid")?"Check sales and costs before spending more on advertising.":selected.channel.includes("none")?"Choose one channel to test first; you have not reported an established channel.":"Improve your current channel before testing one alternative."],
    governance:p[10]+" "+(selected.constraint.includes("compliance")?"Keep a named approval owner.":"Keep human review for claims, spending, sensitive decisions and external publishing."),
    fit:"VAYRAI Professional costs USD 300/month. Consider its assessment, reviewed campaign drafts, planning and supported workflows only if the pilot demonstrates value. External publishing and third-party integrations require authorisation. No revenue or outcome is guaranteed.",
    note:"This is an individualised, rules-based diagnostic from your own answers. Any score is a transparent self-reported maturity index for answered dimensions only, not an industry benchmark, independent audit or prediction. Unanswered dimensions are unassessed; recommendations are provisional until validated. No website inspection or external AI analysis was performed."
   };
 }
 if(typeof module!=="undefined"){module.exports={profiles,choices,build,breakEven};return;}

 const $=id=>document.getElementById(id),form=$("assessment-pro-form"),status=$("assessment-status"),report=$("assessment-report"),content=$("report-content");
 if(!form)return;
 let active=null;
 const industry=form.elements.industry;
 function option(select,value,label){const o=document.createElement("option");o.value=value;o.textContent=label;select.append(o);}
 for(const [k,p] of Object.entries(profiles))option(industry,k,p[0]);
 function checkOptions(k,opts){const group=document.getElementById("multi-"+k);group.replaceChildren();const exclusive=exclusiveKeys[k];for(const [v,label] of Object.entries(opts)){const l=document.createElement("label"),i=document.createElement("input"),s=document.createElement("span");l.className="assessment-choice";i.type="checkbox";i.name=k;i.value=v;s.textContent=label;l.append(i,s);group.append(l);i.addEventListener("change",()=>{if(!i.checked||!exclusive)return;for(const other of group.querySelectorAll("input"))if(other!==i&&(v===exclusive||other.value===exclusive))other.checked=false;});}}
 for(const [k,opts] of Object.entries(choices)){if(k==="industryFocus")continue;if(multiKeys.includes(k))checkOptions(k,opts);else for(const [v,label] of Object.entries(opts))option(form.elements[k],v,label);}
 function updateFocus(){const p=profiles[industry.value];checkOptions("industryFocus",p?{offer:p[1],intake:p[2]+" intake / "+p[3],delivery:p[5],repeat:p[4],unknown:"Not yet known"}:{});}
 industry.addEventListener("change",updateFocus);
 const add=(tag,text,parent=content)=>{const e=document.createElement(tag);e.textContent=String(text);parent.append(e);return e;};
 function showWeek(r){
   const w=r.week;
   content.replaceChildren();
   add("small","FIRST WEEK  /  "+r.business);
   add("h3",w.title);
   if(w.scenario)add("p",w.scenario).className="week-scenario";
   const list=add("div","");list.className="week-grid";
   for(const [label,body] of [["Day 1",w.day1],["Days 2–6",w.test],["Day 7",w.review]]){
     const item=add("div","",list);add("strong",label,item);add("p",body,item);
   }
   $("week-tracker").onclick=()=>{
     const lines=[["Period",w.base,w.measure,"Notes"],["Previous week","","",""]];
     for(let i=1;i<=7;i++)lines.push(["Day "+i,"","",""]);
     const href=URL.createObjectURL(new Blob([lines.map(row=>row.join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"}));
     const link=document.createElement("a");link.download="VAYRAI-week.csv";link.href=href;
     document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(href),3000);
   };
   $("unit-margin").value="";$("unit-result").textContent="";
 }
 $("unit-margin").addEventListener("input",e=>{
   const value=e.target.value.trim(),count=breakEven(value);
   $("unit-result").textContent=!value?"":count===null?"Enter a positive USD amount with up to two decimal places.":count.toLocaleString("en-US")+" additional "+(count===1?"sale":"sales")+" per month would cover the $300 fee at that contribution. Actual results will vary.";
 });
 const submit=form.querySelector("button[type=submit]");
 async function observe(a){
   if(a.researchConsent!=="yes")return {status:"Website research was not requested.",sites:[]};
   if(/^no website(?: yet)?$/i.test(a.website.trim()))return {status:"No website was supplied.",sites:[]};
   const fd=new FormData();fd.set("website",a.website);fd.set("competitor",a.competitor||"");fd.set("consent","yes");
   try{const res=await fetch("/assessment/research",{method:"POST",body:fd,credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(75000)});
     if(!res.ok)return {status:res.status===422?"Website address could not be validated. Enter a public hostname without a page path.":res.status===429?"Today's public research capacity has been reached.":"Website research is temporarily unavailable.",sites:[]};
     return await res.json();
   }catch(e){return {status:"Website research could not be completed. No website findings have been estimated.",sites:[]};}
 }
 const sampleButton=$("view-sample"),back=$("leave-sample");
 function setMode(isExample){
   $("example-message").hidden=back.hidden=!isExample;
   const formCard=form.closest(".assessment-card");
   if(isExample)formCard.before(report);else formCard.after(report);
   for(const id of ["carry-assessment","carry-detail","assessment-subscribe"])$(id).hidden=isExample;
   $("report-title").textContent=isExample?"Sample business growth report":"Your PDF growth report is ready";
 }
 function reveal(){
   report.hidden=false;$("report-title").focus({preventScroll:true});report.scrollIntoView({block:"start"});
 }
 // The example never submits the form, copies user inputs or creates a funnel event.
 function example(){
   if(submit.disabled)return;
   const a={business:"Example Advisory (fictional)",offer:"monthly bookkeeping",
     website:"no website yet",location:"Cape Town",industry:"professional",model:"b2b",
     stage:"established",channel:["referral"],goal:["sales","profit"],size:"small",market:"local",
     bottleneck:["conversion"],followup:"partial",data:"some",enquiries:40,outcomes:8,
     additional:"We have no advertising budget. Two people share the inbox and need to coordinate replies."};
   const r=build(a);
   const sample=window.VayraiAssessmentPDF.compose(a,r,{sites:[],status:"Fictional example. No website was inspected."});
   active={...sample,example:true};
   status.textContent="";
   setMode(true);showWeek(r);reveal();
 }
 sampleButton.disabled=false;
 sampleButton.addEventListener("click",example);
 back.addEventListener("click",()=>{
   report.hidden=true;active=null;status.textContent="";
   if(location.hash==="#example")history.replaceState(null,"",location.pathname+location.search);
   form.elements.website.focus({preventScroll:true});
   form.scrollIntoView({block:"start"});
 });
 let version=0;
 form.addEventListener("input",()=>{
   version++;active=null;report.hidden=true;status.textContent="";
 });
 form.addEventListener("submit",async e=>{
   const requestVersion=version;
   e.preventDefault();if(submit.disabled)return;submit.disabled=sampleButton.disabled=true;active=null;report.hidden=true;
   try{const fd=new FormData(form);const a=Object.fromEntries(fd);for(const k of multiKeys)a[k]=fd.getAll(k);const r=build(a);
     if(!a.website.trim()||!a.location.trim()||!a.stage)throw Error("Complete the business website, market and stage questions.");
     status.textContent=a.researchConsent==="yes"?"Reviewing your public website and preparing the report…":"Preparing your PDF report…";
     const evidence=await observe(a);
     if(requestVersion!==version){status.textContent="Your answers changed. Generate a fresh report.";return;}
     active=window.VayraiAssessmentPDF.compose(a,r,evidence);
     setMode(false);showWeek(r);
     add("p",evidence.status||"Public website research completed.");reveal();
     const checkout=$("assessment-subscribe");if(checkout)checkout.href="/subscription?ref=assessment&goal="+encodeURIComponent(r.selected.goal[0]);
     status.textContent="Your PDF report is ready. Your answers remain in this browser.";
     fetch("/assessment/completed",{method:"POST",credentials:"same-origin",cache:"no-store"}).catch(()=>{});
   }catch(err){status.textContent=err.message||"Please review the fields.";report.hidden=true;active=null;}finally{submit.disabled=sampleButton.disabled=false;}
 });
 const carry=$("carry-assessment");
 if(carry)carry.addEventListener("click",()=>{if(!active||active.example)return;try{const reportText=window.VayraiAssessmentPDF.asText(active);if(reportText.length>22000)throw Error("Report exceeds import limit");sessionStorage.setItem("vayrai-assessment-transfer-v1",JSON.stringify({created:Date.now(),report:reportText}));status.textContent="Report saved temporarily in this tab. Sign in to your workspace and review the report before importing.";}catch(err){status.textContent="Temporary transfer unavailable."; }});
 $("download-report").addEventListener("click",async()=>{if(!active)return;const button=$("download-report");button.disabled=true;try{await window.VayraiAssessmentPDF.download(active);status.textContent="Your PDF has been prepared.";}catch(e){status.textContent="PDF could not be generated. Please try again."; }finally{button.disabled=false;}});
 submit.disabled=false;
 if(location.hash==="#example")example();
})();
