"""Run the VAYRAI bounded agent worker on a dedicated host process.

The worker does not run inside ChatGPT. It needs persistent database, hosting,
service credentials and a real scheduler/always-on host.

Usage: PYTHONPATH=. python -m scripts.worker --once
       PYTHONPATH=. python -m scripts.worker --loop --interval 60
"""
import argparse
import json
import os
import signal
import time
from app import main, autonomy, growth, retention, agents

stop=False

def stop_signal(*_):
    global stop
    stop=True


def once():
    main.init_db()
    out=autonomy.run_cycle(main.db,main.send_mail,main.smtp_configured(),
                           maximum=int(os.getenv('MAX_JOBS_PER_CYCLE','10')),
                           ai_reserve=main.reserve_ai)
    if autonomy.enabled() and out['enabled']:
        with main.db() as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                out['growth_decision']=growth.optimize(c,allow_change=os.getenv('GROWTH_AUTO_OPTIMIZE','false').lower()=='true')
                out['old_growth_events_pruned']=growth.prune(c)
                c.execute('COMMIT')
            except Exception:
                c.execute('ROLLBACK')
                raise
    retention_result={'enabled':False}
    if autonomy.enabled() and out['enabled'] and retention.enabled():
        with main.db() as c:
            retention_result=retention.prune(c)
    with main.db() as c:
        agent_counts=agents.snapshot(c)
    return {"agent_os":{"roles":len(agents.ROLES),"pipeline":agent_counts,"mode":"draft_only"},"enabled":out['enabled'],"processed":out['processed'],"types":[x['kind'] for x in out.get('jobs',[])],"growth_decision":out.get('growth_decision',{}).get('action','no_change'),
            "retention_enabled":retention_result.get('enabled',False)}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--once',action='store_true')
    modes.add_argument('--loop',action='store_true')
    parser.add_argument('--interval',type=int,default=60)
    args=parser.parse_args()
    if args.loop:
        signal.signal(signal.SIGTERM,stop_signal)
        signal.signal(signal.SIGINT,stop_signal)
        while not stop:
            try:
                print(json.dumps(once()),flush=True)
            except Exception as e:
                # Never log submitted lead content or credentials.
                print(json.dumps({'state':'worker_error','exception_type':type(e).__name__}),flush=True)
            for _ in range(max(10,min(args.interval,600))):
                if stop: break
                time.sleep(1)
    else:
        print(json.dumps(once()))
