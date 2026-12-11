"""Optional dedicated workforce worker; deploy only on approved always-on compute."""
import os, signal, time
from urllib.parse import urlsplit, urljoin
import httpx

def public_route_check():
    # Run from the separate dedicated worker, not the website process.
    hosts=("www.vayrai.com","vayrai.com","vayrai-nexus-preview.onrender.com")
    with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as client:
        for host in hosts:
            try:
                outcomes=[]
                for path in ("/health","/subscription","/growth-director/insights","/privacy","/terms"):
                    url="https://"+host+path
                    for hop in range(4):
                        response=client.get(url)
                        if response.status_code not in (301,302,303,307,308):
                            break
                        url=urljoin(url,response.headers.get("location",""))
                        u=urlsplit(url)
                        if u.scheme!="https" or u.netloc not in hosts or u.path!=path or u.query or u.fragment:
                            raise ValueError("Unexpected redirect")
                    outcomes.append(response.status_code)
                    if path=="/health" and response.status_code==200:
                        data=response.json()
                        if data.get("status")!="ok" or data.get("subscription_usd")!=300:
                            raise ValueError("Unexpected service")
                print("VAYRAI_INDEPENDENT_ORIGIN host="+host+" health,subscription,insights,privacy,terms="+",".join(map(str,outcomes)),flush=True)
            except Exception as exc:
                print("VAYRAI_INDEPENDENT_ORIGIN host="+host+" failure="+type(exc).__name__,flush=True)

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
    if os.getenv("WORKER_PUBLIC_ORIGIN_CHECK","false")=="true":
        public_route_check()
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
