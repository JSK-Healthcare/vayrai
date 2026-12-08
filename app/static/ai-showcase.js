"use strict";
(()=>{
 const result=document.getElementById("ai-result"),button=document.getElementById("ai-download");
 if(!result||!button)return;
 button.addEventListener("click",()=>{
   const parts=["VAYRAI AI demonstration — review required"];
   for(const node of result.querySelectorAll("h2,h3,p,.ai-evidence"))parts.push(node.innerText.trim());
   const blob=new Blob([parts.join("\n\n")],{type:"text/plain;charset=utf-8"});
   const url=URL.createObjectURL(blob),a=document.createElement("a");
   a.href=url;a.download="vayrai-ai-draft.txt";document.body.append(a);a.click();a.remove();
   setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
})();
