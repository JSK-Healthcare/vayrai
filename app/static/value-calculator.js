"use strict";
(()=>{
 function calculate(sales,margin,hours,hourly,extra){
   const v=[sales,margin,hours,hourly,extra];
   if(v.some(x=>typeof x!=="number"||!Number.isFinite(x)||x<0)||!Number.isInteger(sales)||v.some(x=>x>100000000)||v.slice(0,4).some(x=>x>1000000))throw new Error("Use valid nonnegative values.");
   const time=hours*hourly, benefit=sales*margin+time, total=300+extra, net=benefit-total;
   return {benefit,total,net,percent:net/total*100,breakEven:time>=total?0:margin>0?Math.ceil((total-time)/margin):null};
 }
 if(typeof module!=="undefined"){module.exports={calculate};return;}
 const form=document.getElementById("value-form");if(!form)return;
 const names=["sales","margin","hours","hourly","costs"];
 const money=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});
 const set=(id,v)=>{document.getElementById("roi-"+id).textContent=v;};
 function update(){
   const inputs=names.map(k=>document.getElementById("roi-"+k));
   try{
     if(inputs.some(x=>!x.validity.valid||x.value===""))throw new Error("Invalid");
     const r=calculate(...inputs.map(x=>Number(x.value)));
     for(const k of ["benefit","total","net"])set(k,money.format(r[k]));
     set("percent",r.percent.toFixed(1)+"%");
     set("break-even",r.breakEven===null?"Not possible at stated margin":r.breakEven.toLocaleString("en-US"));
     set("message",r.net>0?"This scenario exceeds stated costs; results must be measured.":r.net<0?"This scenario does not cover stated costs. Adjust the assumptions or reconsider.":"Illustrative break-even, not verified customer results.");
   }catch(e){
     for(const k of ["benefit","total","net","percent","break-even"])set(k,"—");
     set("message","Enter valid nonnegative amounts and whole sales.");
   }
 }
 form.addEventListener("input",update);form.addEventListener("submit",e=>{e.preventDefault();update();});update();
})();
