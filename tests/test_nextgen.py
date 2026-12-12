from fastapi.testclient import TestClient
from app import main, nextgen as n, brand_media
from pathlib import Path
from PIL import Image

def test_experiment_and_campaign(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"nextgen.db"))
    for k,v in {"NEXTGEN_MARKETING_ENABLED":"true","NEXTGEN_EXPERIMENT_ENABLED":"true","GROWTH_DIRECTOR_ENABLED":"true","GROWTH_DIRECTOR_PAUSED":"false","AUTONOMY_ENABLED":"true","AUTONOMY_KILL_SWITCH":"false"}.items():monkeypatch.setenv(k,v)
    with TestClient(main.app) as client:
        response=client.get("/campaign/es")
        assert response.status_code==200
        assert "Crecimiento empresarial" in response.text
        assert "va_campaign_visitor" not in response.cookies
        assert client.get("/campaign/invalid").status_code==404
        assert client.get("/internal/commercial/assets/2026-12-12/png").status_code==403
        with main.db() as c:
            for v in ("A","B"):
                for i in range(150):
                    visitor=v+str(i).zfill(32)
                    assert n.record(c,"landing_view",visitor,v)
                    if v=="B" and i<60:assert n.record(c,"campaign_checkout_view",visitor,v)
            result=n.optimize(c)
            assert result["status"]=="promoted" and result["B_share"]==80
            assert n.retention(c)["verified_ever_paid"]==0
            assert n.budget(c)["authorised_ad_spend_usd"]==0
            assert len(n.platform_plan())==9

def test_real_png_and_mp4(tmp_path):
    result=brand_media.render(tmp_path)
    assert result["duration_seconds"]==6
    with Image.open(tmp_path/"campaign.png") as im:
        assert im.size==(640,360) and im.format=="PNG"
    assert (tmp_path/"campaign.mp4").read_bytes()[4:8]==b"ftyp"
