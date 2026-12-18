const {test}=require("node:test");
const assert=require("node:assert/strict");
const {build}=require("../app/static/assessment-pro.js");
const {compose,buildPDF,asText}=require("../app/static/assessment-pdf.js");
const a={business:"JSK Healthcare",website:"jskhealthcare.co.za",location:"South Africa",offer:"medical software and devices",industry:"clinic",model:"b2b",stage:"established",goal:"customers",channel:"none",bottleneck:"demand"};
test("clear healthcare supplier report with no invented market position",()=>{
 const r=compose(a,build(a),{status:"Research not requested",sites:[]});
 const t=asText(r);assert.match(t,/business customers in South Africa/);assert.match(t,/qualified buyer enquiries/);assert.doesNotMatch(t,/practice hours|reception response|Not assessed/);
 assert.match(t,/cannot establish search ranking/);assert.match(t,/No comparable financial/);
 const bytes=Buffer.from(buildPDF(r,null));assert.equal(bytes.subarray(0,8).toString(),"%PDF-1.4");
 assert.match(bytes.toString("latin1"),/\/Type \/Pages \/Count [2-9]/);assert.match(bytes.toString("latin1"),/startxref/);
});
test("observed website evidence is included and identified",()=>{
 const r=compose(a,build(a),{sites:[{url:"https://example.com/",homepage:{status:"observed",retrieved:"2026-12-16",url:"https://example.com/",title:"Medical products"},technical:{scores:{seo:78},fetched_at:"2026-12-16"}}]});
 assert.match(asText(r),/Page title: Medical products/);assert.match(asText(r),/Technical SEO 78\/100/);
});

test("premium report contains dedicated cover, brand frame and numbered editorial sections",()=>{
 const r=compose(a,build(a),{status:"Research not requested",sites:[]});
 const pdf=Buffer.from(buildPDF(r,null)).toString("latin1");
 assert.match(pdf,/COMPLIMENTARY BUSINESS ASSESSMENT/);
 assert.match(pdf,/PREPARED FOR/);
 assert.match(pdf,/Executive summary/);
 assert.match(pdf,/90-day action plan/);
 assert.match(pdf,/23 23 549 796 re S/);
 assert.match(pdf,/\/Type \/Pages \/Count [3-9]/);
 assert.equal(asText(r).includes("COMPLIMENTARY BUSINESS ASSESSMENT"),false);
});
test("long client metadata remains present in selectable PDF text",()=>{
 const r=compose(a,build(a),{status:"Research not requested",sites:[]});
 r.business="W".repeat(120);r.website="https://"+ "a".repeat(200)+".example";
 const pdf=Buffer.from(buildPDF(r,null)).toString("latin1");
 assert.match(pdf,/PREPARED FOR/);
 assert.match(pdf,/ASSESSMENT DATE/);
 const rendered=[...pdf.matchAll(/ Tm \(([^\r\n]*)\) Tj ET/g)].map(m=>m[1]).join("");
 assert.ok(rendered.includes(r.website),"full website retained across wrapped lines");
 assert.ok(rendered.includes(r.business),"full business name retained across wrapped lines");
 assert.match(pdf,/startxref/);
});

test("agent strategy is tailored to every selected goal without unverified delivery promises",()=>{
 const input={...a,goal:["customers","operations","profit"],bottleneck:["demand","capacity"],channel:["search","referral"],size:"enterprise",additional:"Automate CRM integration."};
 const r=compose(input,build(input),{sites:[]}),t=asText(r);
 assert.match(t,/100 specialist agent roles across 10 intelligence departments/);
 assert.match(t,/Lead departments: Marketing, Research, Creative and Sales Intelligence/);
 assert.match(t,/Lead departments: Operations, Engineering, Customer and Governance Intelligence/);
 assert.match(t,/Lead departments: Financial, Sales, Operations and Executive Intelligence/);
 assert.match(t,/Daily progress reporting and accountability/);
 assert.match(t,/Ongoing autonomous work and daily reporting are Professional workspace features/);
 assert.match(t,/No daily email is initiated/);
 assert.ok(buildPDF(r,null).length>1000);
});
