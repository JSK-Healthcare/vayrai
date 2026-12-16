const {test}=require("node:test");
const assert=require("node:assert/strict");
const {build,profiles}=require("../app/static/assessment-pro.js");
const a={business:"Example Business",offer:"Local services",location:"Durban",industry:"professional",model:"b2b",market:"local",stage:"established",size:"small",goal:"sales",channel:"referral",bottleneck:"conversion",constraint:"budget",industryFocus:"intake",visibility:"some",followup:"manual",content:"sometimes",operations:"some",retention:"low",financial:"some",data:"low",currency:"ZAR",enquiries:"100",outcomes:"20",revenue:"50000",variableCost:"30000",marketingSpend:"5000",hours:"8"};
test("all 17 sectors produce distinct plans and specific safeguards",()=>{
 assert.equal(Object.keys(profiles).length,17);
 const plans=Object.keys(profiles).map(industry=>build({...a,industry}));
 assert.equal(new Set(plans.map(p=>p.industrySpecific[0] )).size,17);
 assert.equal(new Set(plans.map(p=>p.governance)).size,17);
 assert.match(build({...a,industry:"clinic"}).governance,/patient information/);
 for(const p of plans){assert.equal(p.dimensions.length,7);assert.equal(p.roadmap.length,4);assert.equal(p.business,a.business);}
});
test("individual priorities change with actual bottlenecks, goal, and industry focus",()=>{
 const x=build(a);
 const y=build({...a,goal:"profit",bottleneck:"margin",industryFocus:"delivery",offer:"Enterprise systems",constraint:"capacity",model:"mixed",market:"international",stage:"scale",size:"large"});
 assert.equal(x.dimensions[0].key,"followup");
 assert.notEqual(x.dimensions[0].key,y.dimensions[0].key);
 assert.notDeepEqual(x.roadmap,y.roadmap);
 assert.match(y.context.join(" "),/Enterprise systems/);
 assert.match(y.industrySpecific.join(" "),/Localise/);
});
test("self-reported calculations and honest missing data",()=>{
 const r=build(a);
 assert.match(r.baseline.join(" "),/20.0%/);
 assert.match(r.baseline.join(" "),/ZAR 20,000/);
 assert.match(r.baseline.join(" "),/ZAR 15,000/);
 assert.match(r.baseline.join(" "),/ZAR 250/);
 assert.match(build({...a,enquiries:"",outcomes:"",revenue:"",variableCost:""}).baseline.join(" "),/not available/);
 assert.throws(()=>build({...a,outcomes:"101"}));
 assert.throws(()=>build({...a,revenue:"-1"}));
 assert.throws(()=>build({...a,industry:"constructor"}));
 assert.match(r.note,/not an industry benchmark/);
});

test("seven essential questions produce a useful report without invented scores",()=>{
 const quick={business:"Example",industry:"retail",offer:"Skincare",model:"b2c",goal:"customers",channel:"social",bottleneck:"demand"};
 const r=build(quick);
 assert.equal(r.coverage,0);assert.equal(r.score,null);assert.equal(r.level,"Not assessed");
 assert.equal(r.dimensions.length,7);assert.ok(r.dimensions.every(d=>d.score===null));
 assert.equal(r.roadmap.length,4);assert.equal(r.dimensions[0].key,"visibility");
 assert.match(r.context.join(" "),/Skincare/);
 assert.match(r.note,/Unanswered dimensions are unassessed/);
 assert.ok(!JSON.stringify(r).includes("undefined"));
 const p=build({...quick,visibility:"strong",financial:"low"});
 assert.equal(p.coverage,2);assert.equal(p.score,50);
 assert.equal(p.dimensions.filter(d=>d.score===null).length,5);
 assert.throws(()=>build({...quick,offer:""}));
 assert.throws(()=>build({...quick,channel:""}));
 assert.throws(()=>build({...quick,visibility:"invalid"}));
});

test("healthcare supplier is not treated as a patient-facing practice",()=>{
 const r=build({...a,industry:"clinic",offer:"medical software and devices",model:"b2b",channel:"none",goal:"customers",bottleneck:"demand"});
 assert.match(r.industry,/Healthcare technology/);
 assert.match(r.metrics.join(" "),/buyer enquiries/);
 assert.doesNotMatch(r.roadmap.map(x=>x.join(" ")).join(" "),/reception|appointment scheduling/);
 assert.match(r.channels.join(" "),/not reported an established channel/);
});
