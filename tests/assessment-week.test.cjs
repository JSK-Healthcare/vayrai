const {test}=require("node:test"),assert=require("node:assert/strict");
const {profiles,choices,build,breakEven}=require("../app/static/assessment-pro.js");
const {compose,asText}=require("../app/static/assessment-pdf.js");
const a={business:"Fictional sample",industry:"professional",model:"b2b",goal:"sales",offer:"Bookkeeping",location:"Cape Town",stage:"established",channel:"referral",bottleneck:"conversion",website:"no website yet"};
test("coverage threshold uses USD cents and rounds sales up",()=>{
 for(const [value,n] of [["75",4],["74.99",5],["0.01",30000],["300",1],["600",1],["0",null],["-1",null],["",null],["1.009",null],["1e3",null]])assert.equal(breakEven(value),n);
});
test("one extra conversion only with comparable baseline and headroom",()=>{
 for(const baseline of [{},{enquiries:0,outcomes:0},{enquiries:5,outcomes:5},{enquiries:40}])assert.equal(build({...a,...baseline}).week.scenario,"");
 const r=build({...a,enquiries:40,outcomes:8});assert.match(r.week.scenario,/9 of 40 \(22.5%\)/);
 assert.match(asText(compose(a,r,{sites:[]})),/First week: Follow up/);
});
test("all seven priorities have a measurable exercise and safe tracker headings",()=>{
 const keys=new Set();
 for(const industry of Object.keys(profiles))for(const goal of Object.keys(choices.goal))for(const bottleneck of Object.keys(choices.bottleneck)){
   const r=build({...a,industry,goal,bottleneck,industryFocus:bottleneck==="unclear"?"unknown":""});
   keys.add(r.dimensions[0].key);
   assert.ok(r.week.day1 && r.week.test && r.week.review);
   for(const h of [r.week.measure,r.week.base])assert.match(h,/^[A-Za-z ]+$/);
 }
 assert.equal(keys.size,7);
});

test("only a labelled sample links back to a fixed free assessment without any answers",()=>{
 const {buildPDF}=require("../app/static/assessment-pdf.js");
 const report=compose({...a,website:"example.com"},build({...a,size:"small",goal:["sales","profit"]}),{sites:[]});
 const render=x=>Buffer.from(buildPDF(x,null)).toString("latin1");
 assert.doesNotMatch(render(report),/\/URI \(|Established \? /);
 const sample=render({...report,example:true});
 assert.match(sample,/FICTIONAL SAMPLE/);
 const targets=[...sample.matchAll(/\/URI \(([^)]+)\)/g)].map(x=>x[1]);
 assert.equal(targets.length,Number(sample.match(/\/Type \/Pages \/Count (\d+)/)[1]));
 assert.deepEqual([...new Set(targets)],["https://www.vayrai.com/assessment"]);
});
