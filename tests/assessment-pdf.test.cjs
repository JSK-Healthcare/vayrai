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
