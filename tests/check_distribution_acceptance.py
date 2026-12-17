import json,time,urllib.request,xml.etree.ElementTree as ET,re
from html.parser import HTMLParser
origin="https://www.vayrai.com"
def get(path):
    with urllib.request.urlopen(origin+path,timeout=25) as r:
        return r.status,r.geturl(),r.read().decode("utf-8")
deadline=time.monotonic()+180
while True:
    code,url,body=get("/robots.txt")
    if "Sitemap: "+origin+"/sitemap.xml" in body:break
    if time.monotonic()>deadline:raise RuntimeError("Canonical configuration not yet live")
    time.sleep(5)
_,_,health=get("/health")
print("HEALTH",json.loads(health))
slugs=["first-30-days-with-ai-business-growth","is-300-dollar-ai-growth-subscription-worth-it"]
_,_,sitemap=get("/sitemap.xml")
urls=[x.text for x in ET.fromstring(sitemap).findall("{*}url/{*}loc")]
assert all(u.startswith(origin+"/") for u in urls)
assert all("/portal" not in u and "/internal" not in u for u in urls)
print("CANONICAL_SITEMAP",len(urls),"URLs")
_,_,rss=get("/blog/rss.xml")
links=[x.text for x in ET.fromstring(rss).findall("./channel/item/link")]
for slug in slugs:
    path="/blog/"+slug
    code,url,html=get(path)
    assert code==200 and url==origin+path
    assert origin+path in urls and origin+path in links
    assert 'href="/assessment"' in html and '/subscription?ref=guide' in html
    print("ARTICLE_DISTRIBUTION_PASS",url)
code,url,key=get("/9c47c638af224a92a4fbc69e3d7b5e81.txt")
assert code==200 and url==origin+"/9c47c638af224a92a4fbc69e3d7b5e81.txt" and key.strip()=="9c47c638af224a92a4fbc69e3d7b5e81"
print("INDEXNOW_OWNERSHIP_PASS")
_,_,body=get("/api/growth-director/distribution")
print("DISTRIBUTION_STATUS",json.loads(body))
_,_,body=get("/newsletter")
print("NEWSLETTER_FORM_PRESENT",bool(re.search(r'<form[^>]+action="/newsletter"',body)))
print("DISTRIBUTION_ACCEPTANCE_PASS")
