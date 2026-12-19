const {test}=require("node:test");
const assert=require("node:assert/strict");
const {plans,departments,getPlan,getMetrics}=require("../app/static/command-centre.js");
test("six goals have five distinct stages and practical outputs",()=>{assert.equal(Object.keys(plans).length,6);for(const g of Object.keys(plans)){assert.equal(plans[g].length,5);assert.equal(new Set(plans[g].map(x=>x[0])).size,5);for(let i=0;i<5;i++)assert.equal(getPlan(g,i).length,3);}});
test("ten departments and internally consistent illustrative metrics",()=>{assert.equal(departments.length,10);for(const p of ["30","90"]){const d=getMetrics(p);assert.equal(d.bars.reduce((a,b)=>a+b,0),d.leads);assert.equal(d.conversion,Math.round(d.sales/d.leads*100)+"%");}});
