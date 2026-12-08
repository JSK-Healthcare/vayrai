"""Bounded public research: fixed official data sources, no arbitrary URL fetching.
No scraping, no credentials, no external writes. Separate observed evidence from AI interpretation.
"""
import asyncio,json,os,re
from datetime import datetime,timezone
import httpx
COUNTRIES={"ZA":"South Africa","US":"United States","GB":"United Kingdom","IN":"India","AU":"Australia","CA":"Canada"}
ISO3={"ZA":"ZAF","US":"USA","GB":"GBR","IN":"IND","AU":"AUS","CA":"CAN"}
INDICATORS={"IT.NET.USER.ZS":"Individuals using the Internet (% of population)","SP.POP.TOTL":"Population","NY.GDP.PCAP.CD":"GDP per capita (current US$)"}
# Selected public software companies: public filings, not an exhaustive market or ranking.
COMPANIES={"crm":("Salesforce","0001108524"),"commerce":("Shopify","0001594805"),"marketing":("HubSpot","0001404655")}
_cache={};_attempts=set();_lock=asyncio.Lock()
def ready():return os.getenv("PUBLIC_RESEARCH_ENABLED")=="true"
def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")
async def fetch_json(c,url,params=None,headers=None,cap=2000000):
    async with c.stream("GET",url,params=params,headers=headers) as r:
        r.raise_for_status()
        raw=bytearray()
        async for chunk in r.aiter_bytes():
            raw.extend(chunk)
            if len(raw)>cap:raise ValueError("Source response too large")
    return json.loads(raw)
async def market(c,country):
    if country not in COUNTRIES:raise ValueError("Unsupported country")
    async def indicator(code,label):
        url=f"https://api.worldbank.org/v2/country/{country}/indicator/{code}"
        # Read-only retry for temporary source failures. Each series is independent.
        for attempt in range(2):
            try:
                result=await fetch_json(c,url,{"format":"json","per_page":"12","mrv":"12"})
                if not isinstance(result,list) or len(result)!=2 or not isinstance(result[1],list):raise ValueError("Unexpected source format")
                valid=[r for r in result[1] if isinstance(r,dict) and r.get("countryiso3code")==ISO3[country] and re.fullmatch(r"\d{4}",str(r.get("date",""))) and type(r.get("value")) in (int,float) and abs(r["value"])<1e16]
                if not valid:return None
                r=max(valid,key=lambda x:x["date"])
                return {"label":label,"value":r["value"],"period":r["date"],"url":f"https://data.worldbank.org/indicator/{code}?locations={country}","source":"World Bank"}
            except httpx.HTTPStatusError as e:
                if e.response.status_code not in (408,429,500,502,503,504):return None
            except (httpx.TransportError,ValueError,KeyError,TypeError):pass
            if attempt==0:await asyncio.sleep(0.5)
        return None
    observations=await asyncio.gather(*(indicator(code,label) for code,label in INDICATORS.items()))
    rows=[r for r in observations if r is not None]
    if not rows:raise ValueError("No observations returned")
    return {"title":COUNTRIES[country]+" — digital market context","rows":rows,"retrieved":now(),"note":"Available series: "+str(len(rows))+"/3. Missing series are omitted. Latest available observations may refer to different years. These national indicators do not establish market size, demand or customer revenue."}
async def filings(c,company):
    if company not in COMPANIES:raise ValueError("Unsupported company")
    contact=os.getenv("SEC_RESEARCH_USER_AGENT","").strip()
    # SEC fair-access requires an identifying organization and contact. Do not invent one.
    if not re.fullmatch(r"[A-Za-z0-9 ._-]{2,80} [A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",contact):
        raise ValueError("SEC research contact not configured")
    name,cik=COMPANIES[company]
    result=await fetch_json(c,"https://data.sec.gov/submissions/CIK"+cik+".json",headers={"User-Agent":contact,"Accept":"application/json"},cap=3000000)
    if str(result.get("cik"))!=str(int(cik)):raise ValueError("Company identity mismatch")
    recent=result["filings"]["recent"];rows=[]
    for form,when,accession,doc in zip(recent["form"],recent["filingDate"],recent["accessionNumber"],recent["primaryDocument"]):
        if form not in ("10-K","10-Q","20-F","40-F"):continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",when) or not re.fullmatch(r"\d{10}-\d{2}-\d{6}",accession) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,150}",doc):continue
        rows.append({"label":form,"value":"Public regulatory filing","period":when,"url":f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-','')}/{doc}","source":"SEC EDGAR"})
        if len(rows)>=5:break
    if not rows:raise ValueError("No matching filings")
    return {"title":name+" — recent regulatory filings","rows":rows,"retrieved":now(),"note":"Filing index only; financial figures and competitor claims require reading the linked filings. No model-generated findings."}
async def research(kind,selection,client=None):
    if not ready():raise ValueError("Live research disabled")
    if (kind=="market" and selection not in COUNTRIES) or (kind=="filings" and selection not in COMPANIES) or kind not in ("market","filings"):raise ValueError("Unsupported research")
    key=(kind,selection)
    async with _lock:
        if key in _cache:return _cache[key]
        if key in _attempts:raise ValueError("Research unavailable for this selection")
        if len(_attempts)>=9:raise ValueError("Research capacity reached")
        _attempts.add(key)
        fn=market if kind=="market" else filings
        if client is not None:out=await asyncio.wait_for(fn(client,selection),timeout=25)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(8,connect=4),follow_redirects=False,trust_env=False) as c:
                out=await asyncio.wait_for(fn(c,selection),timeout=25)
        _cache[key]=out
        print("VAYRAI_RESEARCH kind="+kind+" selection="+selection+" result=source_validated rows="+str(len(out["rows"])),flush=True)
        return out


async def prewarm():
    if os.getenv("PUBLIC_RESEARCH_PREWARM")!="true" or not ready():return
    try:
        out=await research("market","ZA")
        print("VAYRAI_RESEARCH_SMOKE result=source_validated rows="+str(len(out["rows"])),flush=True)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError,TimeoutError):
        print("VAYRAI_RESEARCH_SMOKE result=source_unavailable",flush=True)
