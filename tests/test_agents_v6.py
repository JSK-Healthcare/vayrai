"""Growth OS v6 integration and safety tests."""
import os
import tempfile
from unittest.mock import patch
from contextlib import contextmanager
from fastapi.testclient import TestClient
from app import agents, autonomy, main as m, social

@contextmanager
def fresh():
    with tempfile.TemporaryDirectory(prefix="vayrai_v6_") as tmp:
        with patch.object(m,"DATABASE",tmp+"/test.db"):
            m.init_db()
            yield TestClient(m.app)

def sample():
    return {"business":"Demo Studio","audience":"English-speaking small businesses",
            "website":"https://example.com","objective":"qualified_enquiries",
            "channels":["website","linkedin","instagram"]}

def test_public_agent_page():
    with patch.dict(os.environ,{"SOCIAL_FACEBOOK_URL":""}), fresh() as client:
        home=client.get("/")
        assert home.status_code==200
        assert 'href="/agent-os"' in home.text
        agent_page=client.get("/agent-os")
        assert agent_page.status_code==200 and "Nine focused agents" in agent_page.text
        assert "Draft-only" in agent_page.text
        assert len(agents.roles())==9
        assert 'href="/social"' in agent_page.text
        assert 'aria-label="Visit VAYRAI on Facebook"' not in agent_page.text
        with patch.dict(os.environ,{"SOCIAL_FACEBOOK_URL":"https://www.facebook.com/example-vayrai-qa/"}):
            footer=client.get("/agent-os").text
        assert 'href="https://www.facebook.com/example-vayrai-qa/"' in footer
        assert 'aria-label="Visit VAYRAI on Facebook"' in footer
        share=next(item for item in social.sharing_links("https://vayrai.com")
                   if item["name"]=="Facebook")
        assert share["url"]=="https://www.facebook.com/sharer/sharer.php?u=https%3A%2F%2Fvayrai.com"

def test_social_links_are_not_impersonated():
    with patch.dict(os.environ,{"SOCIAL_INSTAGRAM_URL":"https://www.instagram.com/vayrai/",
                                "SOCIAL_X_URL":"https://evil.example/@vayrai",
                                "SOCIAL_LINKEDIN_URL":"http://linkedin.com/company/vayrai"},clear=True):
        assert social.configured_profiles()==[{"name":"Instagram","url":"https://www.instagram.com/vayrai/"}]
        assert not social.valid_profile("https://facebook.com.evil.example/a",("facebook.com",))
        assert not social.valid_profile("https://user:pw@instagram.com/a",("instagram.com",))

def test_private_operator_api_fail_closed():
    with fresh() as client:
        assert client.get("/internal/agents/catalog").status_code==403
        with patch.dict(os.environ,{"AUTONOMY_OPS_SECRET":"x"*40,"AUTONOMY_ENABLED":"false",
                                   "AUTONOMY_KILL_SWITCH":"true"}):
            header={"x-vayrai-autonomy-key":"x"*40}
            assert client.get("/internal/agents/catalog",headers=header).status_code==200
            assert client.post("/internal/agents/playbooks",json=sample(),headers=header).status_code==409
            with m.db() as conn:
                assert conn.execute("SELECT COUNT(*) FROM agent_playbooks").fetchone()[0]==0

def test_worker_drafts_and_reviews_without_external_activity():
    with fresh() as client:
        with patch.dict(os.environ,{"AUTONOMY_OPS_SECRET":"z"*40,
                                   "AUTONOMY_ENABLED":"true","AUTONOMY_KILL_SWITCH":"false",
                                   "LEGAL_APPROVED":"false","CONTENT_AUTOPUBLISH_ENABLED":"false",
                                   "NURTURE_EMAIL_ENABLED":"false","AUDIT_EMAIL_ENABLED":"false",
                                   "CLIENT_LEAD_DELIVERY_ENABLED":"false"}):
            header={"x-vayrai-autonomy-key":"z"*40}
            result=client.post("/internal/agents/playbooks",json=sample(),headers=header)
            assert result.status_code==202,result.text
            identifier=result.json()["playbook_id"]
            sent=[]
            run=autonomy.run_cycle(m.db,lambda *a: sent.append(a),False,maximum=10)
            assert "draft_agent_playbook" in [j["kind"] for j in run["jobs"]]
            assert "review_agent_playbook" in [j["kind"] for j in run["jobs"]]
            assert sent==[]
            doc=client.get("/internal/agents/playbooks/"+identifier,headers=header)
            assert doc.status_code==200
            payload=doc.json()
            assert payload["state"]=="awaiting_review"
            assert payload["quality"]["outbound_actions"]==0
            assert payload["quality"]["passed"] is True
            assert len(payload["report"]["sections"])==9
            assert client.get("/internal/agents/playbooks/"+identifier).status_code==403

def test_invalid_planning_inputs_and_daily_limit():
    with fresh():
        with m.db() as conn:
            for invalid in [dict(sample(),objective="hack"),dict(sample(),channels=["instagram"]*7),
                            dict(sample(),website="http://example.com"),dict(sample(),audience="")]:
                try:agents.create_request(conn,invalid)
                except ValueError:pass
                else:raise AssertionError("Invalid request accepted")
            for _ in range(10):agents.create_request(conn,sample())
            try:agents.create_request(conn,sample())
            except ValueError as exc: assert "limit" in str(exc)
            else: raise AssertionError("Rate limit not enforced")
