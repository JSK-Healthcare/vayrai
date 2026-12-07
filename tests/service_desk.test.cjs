const {test}=require("node:test");
const assert=require("node:assert/strict");
const {nextLead,message,booking}=require("../app/static/service-desk.js");
test("lead pipeline only permits ordered transitions",()=>{
  assert.equal(nextLead("empty","capture"),"new");
  assert.equal(nextLead("new","qualify"),"qualified");
  assert.equal(nextLead("qualified","convert"),"booked");
  assert.throws(()=>nextLead("new","convert"));
});
test("follow-ups and neutral reviews require consent and stop after reply",()=>{
  for(const kind of ["follow","review"]){
    assert.equal(message(kind,false,false),"");
    assert.equal(message(kind,true,true),"");
    assert.ok(message(kind,true,false).length>30);
  }
  assert.match(message("review",true,false),/positive or negative/);
});
test("sample booking exports a tentative calendar event, not a real booking",()=>{
  const r=booking("2099-12-15","10:00");
  assert.match(r.ics,/BEGIN:VCALENDAR/);
  assert.match(r.ics,/STATUS:TENTATIVE/);
  assert.match(r.ics,/NOT A REAL APPOINTMENT/);
  assert.throws(()=>booking("2000-01-01","10:00"));
  assert.throws(()=>booking("2099-12-15","25:00"));
});
