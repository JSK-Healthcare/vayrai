"""Optional dedicated workforce worker; deploy only on approved always-on compute."""
import os, signal, time
from urllib.parse import urlsplit
import httpx

STOP=False
def stop(*_):
    global STOP
    STOP=True

def main():
    probe=os.getenv("WORKFORCE_PROBE_ONLY")=="true"
    if not probe and os.getenv("WORKFORCE_WORKER_ENABLED")!="true":raise SystemExit("Workforce worker disabled")
    base=os.environ["VAYRAI_WORKER_API_URL"].rstrip("/")
    parts=urlsplit(base)
    if parts.scheme!="https" or not parts.hostname or parts.username or parts.password or parts.path or parts.query or parts.fragment:raise SystemExit("HTTPS origin required")
    key=os.environ["AUTONOMY_OPS_SECRET"]
    if len(key)<32:raise SystemExit("Strong worker secret required")
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    last_blocked=None
    with httpx.Client(timeout=httpx.Timeout(60,connect=5),follow_redirects=False) as c:
        while not STOP:
            try:
                r=c.post(base+("/internal/production/probe" if probe else "/internal/workforce/tick"),headers={"x-vayrai-autonomy-key":key})
                if r.status_code==200:
                    last_blocked=None
                    print(("VAYRAI_WORKER_PROBE "+str(bool(r.json().get("persistent_mount"))) if probe else "workforce_tick_processed="+str(bool(r.json().get("processed")))),flush=True)
                elif probe or r.status_code not in (403,409):
                    print("workforce_tick_http="+str(r.status_code),flush=True)
                elif last_blocked != r.status_code:
                    last_blocked=r.status_code
                    print("workforce_tick_blocked_http="+str(r.status_code),flush=True)
            except (httpx.HTTPError,ValueError,TypeError):print("workforce_tick_unavailable",flush=True)
            for _ in range(30):
                if STOP:break
                time.sleep(1)

if __name__=="__main__":main()
