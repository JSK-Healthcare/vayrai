"""Read-only public homepage evidence. No arbitrary paths, credentials, redirects
to unrelated hosts, local-network access, scripts or model prompt execution."""
import asyncio, http.client, ipaddress, re, socket, ssl, time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from . import omni2

MAX_BYTES=384*1024
def public_ipv4(host):
    records=socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)
    ips={r[4][0] for r in records}
    if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast or ipaddress.ip_address(ip).is_reserved for ip in ips):
        raise ValueError("Not a public website")
    return sorted(ips)[0]

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,ip):
        super().__init__(host,443,timeout=5,context=ssl.create_default_context())
        self.ip=ip
    def connect(self):
        raw=socket.create_connection((self.ip,443),timeout=5)
        try:self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except Exception:
            raw.close()
            raise

def clean(s,limit=300):
    return re.sub(r"\s+"," ",str(s)).strip()[:limit]

class Evidence(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title=[];self.h1=[];self.description="";self.tag=None
        self.skip=0;self.headings=0;self.h2=[];self.links=[];self.link=None;self.subheading=None
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","template","noscript"):self.skip+=1
        if self.skip:return
        if tag=="title":self.tag="title"
        elif tag=="h1" and self.headings<3:
            self.tag="h1";self.headings+=1
        elif tag=="h2" and len(self.h2)<6:self.subheading=[]
        elif tag=="a" and len(self.links)<60:self.link=[]
        elif tag=="meta":
            a=dict(attrs)
            if str(a.get("name","")).lower()=="description" and not self.description:self.description=clean(a.get("content",""),400)
    def handle_endtag(self,tag):
        if tag in ("script","style","template","noscript") and self.skip:self.skip-=1
        if tag=="h2" and self.subheading is not None:
            label=clean(" ".join(self.subheading),100)
            if label and label not in self.h2:self.h2.append(label)
            self.subheading=None
        if tag=="a" and self.link is not None:
            label=clean(" ".join(self.link),80)
            if label and label not in self.links:self.links.append(label)
            self.link=None
        if tag==self.tag:
            if tag=="h1":self.h1.append(" / ")
            self.tag=None
    def handle_data(self,data):
        if self.skip:return
        if self.subheading is not None and sum(map(len,self.subheading))<300:self.subheading.append(data)
        if self.link is not None and sum(map(len,self.link))<180:self.link.append(data)
        if not self.tag:return
        out=self.title if self.tag=="title" else self.h1
        if sum(map(len,out))<1500:out.append(data)
    def result(self):
        calls=[v for v in self.links if re.search(r"\b(contact|enquir\w*|inquir\w*|quote|demo|book|buy|shop|order|pricing|trial)\b",v,re.I)][:5]
        return {"title":clean(" ".join(self.title),200),"description":self.description,"heading":clean(" ".join(self.h1).strip(" /"),300),"sections":self.h2[:6],"calls_to_action":calls}

def homepage(url):
    current=omni2.canonical(url);original=urlsplit(current).hostname
    aliases={original,original[4:] if original.startswith("www.") else "www."+original}
    for _ in range(3):
        host=urlsplit(current).hostname
        conn=PinnedHTTPS(host,public_ipv4(host))
        try:
            conn.request("GET","/",headers={"User-Agent":"VAYRAI public website diagnostic/1.0","Accept":"text/html","Accept-Encoding":"identity","Connection":"close"})
            res=conn.getresponse()
            if res.status in (301,302,303,307,308):
                dest=omni2.canonical(urljoin(current,res.getheader("Location","")))
                if urlsplit(dest).hostname not in aliases or dest==current:raise ValueError("Unsupported redirect")
                current=dest;continue
            if res.status!=200 or "text/html" not in res.getheader("Content-Type","").lower():raise ValueError("Homepage unavailable")
            if res.getheader("Content-Encoding","identity").lower() not in ("identity",""):raise ValueError("Unsupported encoding")
            raw=bytearray();deadline=time.monotonic()+6
            while len(raw)<MAX_BYTES and time.monotonic()<deadline:
                chunk=res.read1(min(16384,MAX_BYTES-len(raw)))
                if not chunk:break
                raw.extend(chunk)
            parser=Evidence();parser.feed(raw.decode("utf-8",errors="replace"));out=parser.result()
            return {"url":current,"status":"observed","retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds"),**out}
        finally:conn.close()
    raise ValueError("Redirect limit")

async def inspect_site(url,technical):
    async def safe_home():
        try:return await asyncio.wait_for(asyncio.to_thread(homepage,url),timeout=18)
        except (OSError,ValueError,TimeoutError,http.client.HTTPException):return {"url":url,"status":"unavailable"}
    if technical:
        home,tech=await asyncio.gather(safe_home(),omni2.inspect(url))
    else:home,tech=await safe_home(),{"scores":{},"note":"Technical checks are not enabled."}
    return {"url":url,"homepage":home,"technical":tech}
async def inspect_sites(urls,technical=False):
    sites=await asyncio.gather(*(inspect_site(url,technical) for url in urls))
    return {"status":"Website research completed where public information was accessible. Findings are limited to the homepage and available mobile technical tests.","sites":sites}
