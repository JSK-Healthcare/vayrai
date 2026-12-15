(()=>{"use strict";
const node=document.currentScript;
const id=node?.dataset.measurementId;
const paths=new Set(["/","/workforce","/solutions","/operations","/value","/social","/markets"]);
if(!/^G-[A-Z0-9]{6,20}$/.test(id||"")||!paths.has(location.pathname)||location.search||location.hash||!["www.vayrai.com","vayrai.com"].includes(location.hostname))return;
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload();});
window.dataLayer=window.dataLayer||[];
function gtag(){window.dataLayer.push(arguments);}
gtag("consent","default",{analytics_storage:"denied",ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"});
gtag("consent","update",{analytics_storage:"granted"});
gtag("js",new Date());
gtag("config",id,{send_page_view:false,allow_google_signals:false,allow_ad_personalization_signals:false,allow_ad_user_data:false, page_location:"https://www.vayrai.com"+location.pathname,page_referrer:"",page_title:"VAYRAI "+(location.pathname==="/"?"Home":location.pathname.slice(1))});
gtag("event","page_view",{send_to:id,page_location:"https://www.vayrai.com"+location.pathname,page_referrer:"",page_title:"VAYRAI "+(location.pathname==="/"?"Home":location.pathname.slice(1))});
const script=document.createElement("script");script.async=true;script.referrerPolicy="no-referrer";script.src="https://www.googletagmanager.com/gtag/js?id="+encodeURIComponent(id);document.head.appendChild(script);
})();
