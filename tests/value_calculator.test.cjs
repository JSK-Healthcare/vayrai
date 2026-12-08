const {test}=require("node:test");
const assert=require("node:assert/strict");
const {calculate}=require("../app/static/value-calculator.js");
test("six incremental $50 contribution sales cover subscription",()=>assert.deepEqual(calculate(6,50,0,25,0),{benefit:300,total:300,net:0,percent:0,breakEven:6}));
test("additional costs and realizable time value included",()=>assert.deepEqual(calculate(8,50,10,25,50),{benefit:650,total:350,net:300,percent:300/350*100,breakEven:2}));
test("no contribution margin and no time savings cannot break even",()=>assert.equal(calculate(0,0,0,0,0).breakEven,null));
test("reject invalid assumptions",()=>{for(const bad of [-1,NaN,Infinity,0.5])assert.throws(()=>calculate(bad,50,0,25,0));});
