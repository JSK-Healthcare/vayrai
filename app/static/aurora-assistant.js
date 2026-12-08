"use strict";
(()=>{
 const topics={
 growth:["How can I improve business growth?","Start by choosing one measurable outcome: qualified enquiries, bookings or repeat purchases. Run a growth mission to receive a strategy, research protocol and campaign draft. Review the work before implementing it."],
 assessment:["How do I assess my business?","Use the free business assessment. Your industry, goal and selected maturity levels determine the readiness score and 30-day plan. The assessment is not a live audit of your website."],
 booking:["How can VAYRAI help with bookings?","Explore the customer desk in Solutions. It demonstrates appointment selection, calendar export and receptionist replies. A real booking integration requires a connected calendar."],
 pricing:["What does VAYRAI cost?","VAYRAI Professional is USD 300 per month, with access to all supported modules and usage safeguards. The public examples and guided assessment are free. Checkout is not yet available."],
 ai:["Can I try live AI?","Yes. Open the public AI pilot to request a nonconfidential business growth plan or campaign example through OpenRouter. Verified successful outputs are shared to conserve free usage. No private information or paid fallback."]
 };
 if(typeof module!=="undefined"){module.exports={topics};return;}
 const log=document.getElementById("deck-chatlog");
 if(!log)return;
 function add(text,user){const el=document.createElement("div");el.className="deck-bubble"+(user?" user":"");el.textContent=text;log.append(el);log.scrollTop=log.scrollHeight;}
 document.querySelectorAll(".deck-chat-actions button[data-question]").forEach(btn=>btn.addEventListener("click",()=>{
   const q=btn.dataset.question;
   if(q==="reset"){log.replaceChildren();add("Welcome to VAYRAI. Choose a question to explore the platform.",false);return;}
   if(!Object.hasOwn(topics,q))return;
   if(log.children.length>19){log.firstElementChild.remove();log.firstElementChild.remove();}
   add(topics[q][0],true);add(topics[q][1],false);
 }));
 document.querySelectorAll(".deck-agent").forEach(a=>a.addEventListener("click",()=>{const el=document.getElementById(a.hash.slice(1));if(el)el.open=true;}));
})();
