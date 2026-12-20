"""Native no-referrer forms must work only on the canonical same-origin portal."""
import asyncio
import pytest
from fastapi import HTTPException
from starlette.requests import Request
from app import main

def req(origin, site, host="www.vayrai.com"):
    h=[(b"host",host.encode())]
    if origin is not None:h.append((b"origin",origin.encode()))
    if site is not None:h.append((b"sec-fetch-site",site.encode()))
    return Request({"type":"http","scheme":"https","server":(host,443),"path":"/portal/onboarding","method":"POST","headers":h})

@pytest.mark.parametrize("handler",[main.tenant_onboarding_save,main.tenant_activate])
@pytest.mark.parametrize("origin,site,host,expected",[
    ("null","same-origin","www.vayrai.com",429),
    (None,"same-origin","www.vayrai.com",429),
    ("https://www.vayrai.com","same-origin","www.vayrai.com",429),
    ("https://www.vayrai.com",None,"www.vayrai.com",429),
    ("null","cross-site","www.vayrai.com",403),
    ("null","same-site","www.vayrai.com",403),
    (None,None,"www.vayrai.com",403),
    ("https://attacker.example","cross-site","www.vayrai.com",403),
    ("https://www.vayrai.com","cross-site","www.vayrai.com",403),
    ("null","same-origin","attacker.example",403),
])
def test_native_onboarding_origin(monkeypatch,handler,origin,site,host,expected):
    monkeypatch.setattr(main,"nexus_tenant",lambda token:{"id":"fixture"})
    def stop_before_mutation(*args):
        raise HTTPException(429,"fixture: reached throttle")
    monkeypatch.setattr(main,"throttle",stop_before_mutation)
    if handler is main.tenant_onboarding_save:
        coro=handler(req(origin,site,host),token="fixture",industry="retail",objective="lead_capture",channel="website")
    else:
        coro=handler(req(origin,site,host),token="fixture",confirm="yes")
    with pytest.raises(HTTPException) as err:asyncio.run(coro)
    assert err.value.status_code==expected
