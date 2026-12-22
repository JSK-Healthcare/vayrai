import sqlite3
from app.phase2_policy import FreePolicy, reserve, rank, public_cache_key, creative_review, report

def test_quota():
    c=sqlite3.connect(":memory:")
    assert not reserve(c,"groq","day",FreePolicy(2,10),1)
    p=FreePolicy(2,10,True)
    assert reserve(c,"groq","day",p,6)
    assert not reserve(c,"groq","day",p,5)
    assert reserve(c,"groq","day",p,4)
    assert not reserve(c,"groq","day",p,1)
    assert reserve(c,"groq","next",p,10)

def test_rank():
    good=dict(provider="free",verified=True,available=True,zero_price=True,remaining=1)
    assert rank([dict(good,provider="paid",zero_price=False),good]) == [good]

def test_cache():
    assert public_cache_key("a",{"x":1},"1") != public_cache_key("a",{"x":1},"2")

def test_review():
    assert creative_review({})["score"] == 0
    assert not creative_review({})["publish_authorized"]

def test_report():
    assert not report([("groq",1,10)])["billing_verified"]
