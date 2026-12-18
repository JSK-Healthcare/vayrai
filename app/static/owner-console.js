(() => {
  'use strict';
  const status = document.getElementById('owner-status');
  const panel = document.getElementById('owner-results');
  const form = document.getElementById('owner-access');
  const kpis = document.getElementById('owner-kpis');
  const sources = document.getElementById('owner-sources');
  const drafts = document.getElementById('owner-drafts');
  const media = document.getElementById('owner-media');
  let token = new URLSearchParams(location.hash.slice(1)).get('access') || '';
  history.replaceState(null, '', location.pathname);
  const currency = n => new Intl.NumberFormat('en-US', {style:'currency',currency:'USD'}).format(Number(n || 0));
  const node = (tag, text, cls) => { const x=document.createElement(tag); x.textContent=String(text); if(cls)x.className=cls;return x; };
  const card = (parent,label,value) => {const x=node('article','','card');x.append(node('p',label),node('h2',value));parent.append(x);};
  const pilotPanel=document.getElementById('jsk-pilot-panel'),pilotContent=document.getElementById('jsk-pilot-content'),pilotForm=document.getElementById('jsk-pilot-baseline'),pilotFields=document.getElementById('jsk-pilot-fields'),pilotSave=document.getElementById('jsk-pilot-save-status');
  function close() {pilotPanel.hidden=true;pilotContent.replaceChildren();pilotForm.reset();pilotFields.replaceChildren();pilotForm.hidden=true;pilotSave.textContent='';token='';panel.hidden=true;form.hidden=false;kpis.replaceChildren();sources.replaceChildren();drafts.replaceChildren();media.replaceChildren();status.textContent='Private session closed. Request a new access link.';}
  async function loadPilot(current) {
    try {
      const r=await fetch('/internal/pilot/jsk',{headers:{'x-vayrai-dashboard-token':current},cache:'no-store',credentials:'same-origin',redirect:'error'});
      if(current!==token)return;
      pilotPanel.hidden=false;pilotContent.replaceChildren();pilotFields.replaceChildren();pilotForm.hidden=true;
      if(!r.ok){pilotContent.append(node('p','Pilot storage or access unavailable.'));return;}
      const x=await r.json();if(current!==token)return;
      pilotContent.append(node('p','Status: '+x.status));
      if(!x.profile)return;
      const grid=node('div','','cards');
      card(grid,'Enterprise',x.profile.business);card(grid,'Division',x.profile.division);card(grid,'Recorded specialist missions',x.mission_count);card(grid,'Model inference',x.model_inference);
      pilotContent.append(grid,node('p',x.profile.objective),node('p',x.storage));
      if(x.latest_cycle){const c=x.latest_cycle;pilotContent.append(node('h3','Latest observed growth cycle'),node('p',c.observed_at),node('p',c.priority));
        for(const w of c.website||[])pilotContent.append(node('p',w.path+' · '+(w.http||w.error||'not verified')+(w.ms===undefined?'':' · '+w.ms+' ms')));
        for(const m of (c.market&&c.market.rows)||[])pilotContent.append(node('p',m.label+': '+m.value+' ('+m.period+', '+m.source+')'));
      }
      for(const m of x.missions||[]){const d=node('details');d.append(node('summary',m.title+' · '+m.mission.state),node('p',m.execution));for(const a of m.actions||[])d.append(node('p',a));for(const t of m.mission.tasks||[]){d.append(node('h4',t.artifact.title));for(const item of t.artifact.items||[])d.append(node('p',item));}pilotContent.append(d);}
      if(x.baselines&&x.baselines.length){const b=x.baselines[0];pilotContent.append(node('h3','Latest owner-reported baseline'),node('p',b.period_end));for(const [k,v] of Object.entries(b.values))pilotContent.append(node('p',(x.metric_labels[k]||k)+': '+(v===null?'Not supplied':v)));}
      for(const [k,label] of Object.entries(x.metric_labels||{})){const l=node('label',label);const i=document.createElement('input');i.name=k;i.type='number';i.min='0';i.max='1000000000000';i.step=k.endsWith('_zar')?'0.01':'1';l.append(i);pilotFields.append(l);}
      pilotForm.hidden=false;
    }catch(_){if(current===token){pilotPanel.hidden=false;pilotContent.replaceChildren(node('p','Pilot unavailable.'));}}
  }
  pilotForm.addEventListener('submit',async e=>{
    e.preventDefault();if(!token)return;const current=token,fd=new FormData(pilotForm),period=fd.get('period_end'),values={};
    for(const [k,v] of fd.entries())if(k!=='period_end')values[k]=v===''?null:String(v);
    const b=pilotForm.querySelector('button');b.disabled=true;
    try{const r=await fetch('/internal/pilot/jsk/baseline',{method:'POST',headers:{'x-vayrai-dashboard-token':current,'Content-Type':'application/json'},credentials:'same-origin',cache:'no-store',body:JSON.stringify({period_end:period,values})});if(current!==token)return;if(!r.ok)throw Error('Invalid figures, period or expired session.');pilotSave.textContent='Baseline saved.';await loadPilot(current);}catch(err){if(current===token)pilotSave.textContent=err.message||'Save unavailable.';}finally{b.disabled=false;}
  });
  async function load() {
    if(!token)return;
    const current = token;
    status.textContent='Checking private dashboard access…';
    try {
      const r=await fetch('/internal/commercial/dashboard',{headers:{'x-vayrai-dashboard-token':current},cache:'no-store',credentials:'same-origin',redirect:'error'});
      if(!r.ok){close();return;}
      const data=await r.json(); if(current!==token)return;
      const m=data.metrics;
      kpis.replaceChildren();sources.replaceChildren();drafts.replaceChildren();media.replaceChildren();
      const report=data.distribution;
      if(report){
        const q=report.delivery;
        if(report.creative)card(kpis,'Channel drafts today',String(report.creative.variants));
        if(q){
          card(kpis,'Brand worker receipts today',String(q.confirmed_today));
          card(kpis,'Waiting / in progress / review',q.queued+' / '+q.claimed+' / '+q.review);
        }
        if(report.traffic!==null)card(kpis,'Opted-in home entries · 30 days',String(report.traffic));
        if(report.paid_evidence!==null)card(kpis,'Active Professional accounts with a $300 receipt',String(report.paid_evidence));
        for(const row of report.sources||[]){
          card(sources,row.source+' · 30 days',row.entries+' entries / '+row.completed+' assessments / '+row.plan_views+' plan views');
        }
        for(const [name,detail] of Object.entries(report.channels||{}))card(sources,name,detail);
        sources.append(node('p','Only consenting browsers are counted. Worker receipts exclude posts scheduled directly on the networks.'));
      }
      if(data.media_day){for(const kind of (report?.assets||['png','mp4']).filter(x=>['png','mp4','zip'].includes(x))){const b=node('button','Download '+kind.toUpperCase());b.type='button';b.addEventListener('click',async()=>{try{const rr=await fetch('/internal/commercial/assets/'+data.media_day+'/'+kind,{headers:{'x-vayrai-dashboard-token':token},cache:'no-store'});if(!rr.ok)throw Error();const url=URL.createObjectURL(await rr.blob());const a=document.createElement('a');a.href=url;a.download='vayrai-'+data.media_day+'.'+kind;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(_){status.textContent='Media unavailable or session expired.';}});media.append(b);}}else media.append(node('p','No generated media available today.'));
      [['Gross receipts',currency(m.gross_receipts_usd)],['Estimated MRR',currency(m.estimated_mrr_usd)],['Verified active customers',m.verified_active_accounts],['Pending checkouts',m.account_status.pending||0],['Paid portal links issued',m.paid_portal_tokens_issued],['Verified payment notifications',m.verified_notifications],['Campaign drafts',m.draft_count],['Published insights',m.published_articles],['Service reminders attempted',m.service_reminders_attempted]].forEach(([a,b])=>card(kpis,a,b));
      if(data.omni4&&data.omni4.data){const x=data.omni4.data;card(kpis,'OMNI 4 priority',x.cycle.next);card(kpis,'OMNI 4 source groups',x.market.retrieved);card(kpis,'OMNI 4 opportunities',x.acquisition.opportunities.length);card(kpis,'OMNI 4 policy checks',x.evolution.policy_self_checks);card(kpis,'OMNI 4 proposed reinvestment',currency(x.profit.recommended_reinvestment_usd));}if(data.integrations){const x=data.integrations;card(kpis,'Verified commercial integration checks',x.verified||0);for(const [name,v] of Object.entries(x.connections||{}))card(kpis,'Integration: '+name,v.status);}if(data.independent_models){const x=data.independent_models;card(kpis,'Individual model outputs',x.model_powered_roles+' / 100');card(kpis,'Independent model jobs',x.jobs);card(kpis,'Model rollout attempts',x.attempts);card(kpis,'Scoped external reads passed',x.external_read_passes);card(kpis,'External writes',x.external_write_actions);}if(data.agent_execution){const x=data.agent_execution;card(kpis,'OMNI persistent jobs today',x.jobs);card(kpis,'OMNI internal artifacts',x.artifacts);card(kpis,'OMNI validated model votes',x.model_votes);card(kpis,'OMNI consensus agreements',x.consensus_agreements);card(kpis,'OMNI completed jobs',x.states.completed||0);card(kpis,'OMNI needs evidence or review',(x.states.needs_evidence||0)+(x.states.needs_review||0));card(kpis,'OMNI failed jobs',x.states.failed||0);}if(data.customer_success){const x=data.customer_success;card(kpis,"Consented assessments completed (30d)",x.assessment_completed_30d);card(kpis,"Assessment checkout-page visits (30d)",x.assessment_checkout_views_30d);card(kpis,"Assessment to checkout page rate",x.checkout_view_rate===null?"Insufficient data":(100*x.checkout_view_rate).toFixed(1)+"%");card(kpis,"Paid accounts with first step recorded",x.explicit_first_step_completed+" / "+x.active_verified_paid_accounts);card(kpis,"Onboarding support attempts",x.activation_help_attempts);}
      Object.entries(m.source_breakdown||{}).forEach(([name,v])=>card(sources,name.replaceAll('_',' '),v.checkouts+' checkouts / '+v.paid_accounts+' paid'));
      for(const d of data.ai_campaign_drafts||[]){const x=node('article','','card');x.append(node('h3',d.headline),node('p',d.run_day));try{const obj=JSON.parse(d.body);const fields=obj.draft||obj.result||obj;for(const [key,value] of Object.entries(fields)){x.append(node('h4',key.replaceAll('_',' ')),node('p',typeof value==='string'?value:JSON.stringify(value,null,2)));}}catch(_){x.append(node('p',d.body));}drafts.append(x);}
      if(!drafts.children.length)drafts.append(node('p','No model-generated draft is recorded yet.'));
      status.textContent='Verified live database metrics • checkout '+(data.billing_ready?'enabled':'paused')+' • workforce '+(data.worker_enabled?'configured':'not ready');
      panel.hidden=false;form.hidden=true;
      await loadPilot(current);
    } catch (_) {status.textContent='Dashboard unavailable. Try refreshing or request another access link.';}
  }
  document.getElementById('owner-refresh').addEventListener('click',load);
  document.getElementById('owner-signout').addEventListener('click',close);
  if(token){load();setTimeout(close,1200000);}
})();