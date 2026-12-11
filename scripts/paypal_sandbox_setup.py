"""Provision VAYRAI sandbox catalog and recurring plans. Never connects to live PayPal.
Read-only discovery first; existing mismatched resources are not modified.
No subscriptions or charges are created. Run only with sandbox credentials.
"""
import os
import json
import httpx
import uuid
from decimal import Decimal
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

BASE="https://api-m.sandbox.paypal.com"
PRODUCT="VAYRAI OMNI"
PLANS={"PRO":("VAYRAI Professional Monthly",300)}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request(path,token=None,body=None,request_id=None,credentials=None):
    if not path.startswith("/v1/"):raise ValueError("Unexpected path")
    headers={"Accept":"application/json"}
    data=None
    if credentials:
        if path!="/v1/oauth2/token":
            raise ValueError("Credentials permitted only for sandbox OAuth")
        # Use standard Basic authentication and form encoding, equivalent to
        # curl --user ... -d grant_type=client_credentials. No environment
        # proxy or .netrc overrides and no redirects with credentials.
        with httpx.Client(timeout=25,follow_redirects=False,trust_env=False) as client:
            response=client.post(BASE+path,auth=httpx.BasicAuth(*credentials),
                data={"grant_type":"client_credentials"},
                headers={"Accept":"application/json","Accept-Language":"en_US"})
        if response.status_code!=200:
            print("VAYRAI sandbox OAuth endpoint HTTP "+str(response.status_code),flush=True)
            raise HTTPError(BASE+path,response.status_code,"Sandbox OAuth rejected",None,None)
        print("VAYRAI sandbox OAuth endpoint HTTP 200",flush=True)
        return response.json()
    else:
        headers["Authorization"]="Bearer "+token
        if body is not None:
            headers["Content-Type"]="application/json"
            data=json.dumps(body).encode()
    if request_id:headers["PayPal-Request-Id"]=request_id
    with build_opener(NoRedirect()).open(Request(BASE+path,data=data,headers=headers),timeout=25) as r:
        return json.load(r)

def rid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"vayrai-paypal-sandbox-v1:"+name))

def all_items(path,key,token,extra=None):
    result=[]
    for page in range(1,101):
        query={"page":page,"page_size":20,"total_required":"true",**(extra or {})}
        data=request(path+"?"+urlencode(query),token)
        items=data.get(key)
        if not isinstance(items,list):raise ValueError("Unexpected list response")
        result.extend(items)
        pages=data.get("total_pages")
        if pages is not None:
            if page>=int(pages):return result
        elif len(items)<20 and not any(link.get("rel")=="next" for link in data.get("links",[])):
            return result
    raise ValueError("Catalog too large for safe duplicate checks")

def choose(items,name):
    matches=[x for x in items if str(x.get("name","")).strip().casefold()==name.casefold()]
    if len(matches)>1:raise ValueError("Multiple matching resources; review sandbox dashboard before retrying")
    return matches[0] if matches else None

def valid_plan(p,product_id,price):
    cycles=p.get("billing_cycles",[])
    if p.get("product_id")!=product_id or p.get("status")!="ACTIVE" or len(cycles)!=1:return False
    c=cycles[0];f=c.get("frequency",{});v=c.get("pricing_scheme",{}).get("fixed_price",{})
    prefs=p.get("payment_preferences",{});fee=prefs.get("setup_fee",{})
    taxes=p.get("taxes",{})
    return (c.get("tenure_type")=="REGULAR" and c.get("total_cycles")==0 and
        f.get("interval_unit")=="MONTH" and f.get("interval_count")==1 and
        v.get("currency_code")=="USD" and Decimal(str(v.get("value")))==Decimal(price) and
        Decimal(str(fee.get("value",0)))==0 and Decimal(str(taxes.get("percentage",0)))==0)

def provision_plans(creds):
    if os.getenv("PAYPAL_MODE","sandbox")!="sandbox":raise ValueError("Only sandbox mode permitted")
    if not all(creds):raise ValueError("Configure both sandbox credentials first")
    token=request("/v1/oauth2/token",credentials=creds)["access_token"]
    print("Sandbox OAuth authenticated",flush=True)
    products=all_items("/v1/catalogs/products","products",token)
    product=choose(products,PRODUCT)
    if product is None:
        product=request("/v1/catalogs/products",token,{"name":PRODUCT,"description":"VAYRAI business software subscription (sandbox)","type":"SERVICE","home_url":"https://vayrai.com"},rid("product"))
    product_id=product["id"]
    detail=request("/v1/catalogs/products/"+product_id,token)
    if detail.get("type")!="SERVICE":raise ValueError("Existing product is not a service; review manually")
    existing=all_items("/v1/billing/plans","plans",token,{"product_id":product_id})
    output={}
    for key,(name,price) in PLANS.items():
        p=choose(existing,name)
        if p is None:
            p=request("/v1/billing/plans",token,{"product_id":product_id,"name":name,
              "description":"VAYRAI "+key.title()+" monthly sandbox subscription","status":"ACTIVE",
              "billing_cycles":[{"frequency":{"interval_unit":"MONTH","interval_count":1},"tenure_type":"REGULAR","sequence":1,"total_cycles":0,
                  "pricing_scheme":{"fixed_price":{"value":str(price)+".00","currency_code":"USD"}}}],
              "payment_preferences":{"auto_bill_outstanding":True,"setup_fee":{"value":"0.00","currency_code":"USD"},"setup_fee_failure_action":"CANCEL","payment_failure_threshold":1}},rid("plan:"+product_id+":"+key))
        detail=request("/v1/billing/plans/"+p["id"],token)
        if not valid_plan(detail,product_id,price):raise ValueError("Plan configuration mismatch; review existing plan manually")
        output[key]=detail["id"]
    return token,output

def main():
    creds=(os.environ.get("PAYPAL_SANDBOX_CLIENT_ID",""),os.environ.get("PAYPAL_SANDBOX_CLIENT_SECRET",""))
    _,output=provision_plans(creds)
    print("Sandbox plans verified. No customer subscriptions or payments created.")
    for key,value in output.items():print("PAYPAL_PLAN_"+key+"="+value)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
            f.write("## VAYRAI sandbox plans\n\n")
            for key,value in output.items():f.write("- PAYPAL_PLAN_"+key+": "+value+"\n")
            f.write("\nNo live charges, subscription creation, or webhook changes. Configure the isolated sandbox listener separately.\n")
    return 0

if __name__=="__main__":
    try:raise SystemExit(main())
    except HTTPError as e:
        print("PayPal sandbox request failed: HTTP",e.code,". Check credentials and dashboard before retrying.")
        raise SystemExit(1)
    except (URLError,OSError,ValueError,KeyError,TypeError,ArithmeticError) as e:
        # Never print provider response, credentials or token.
        print(str(e) if type(e) is ValueError else "Sandbox setup could not be verified. Review configuration.")
        raise SystemExit(1)
