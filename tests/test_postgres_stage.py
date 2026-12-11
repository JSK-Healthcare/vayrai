import sqlite3
import pytest
from app.postgres_stage import Row, translate

def test_sqlite_row_contract():
    r=Row(["id","count"],["a",4])
    assert r[0]=="a" and r["count"]==4 and tuple(r)==("a",4)
    assert dict(r)=={"id":"a","count":4}
def test_bind_and_literal():
    assert translate("SELECT '?', x FROM tenants WHERE id=?",("x",))=="SELECT '?', x FROM tenants WHERE id=%s"
    assert translate("SELECT * FROM tenants WHERE id LIKE 'a%' AND id=?",("x",))=="SELECT * FROM tenants WHERE id LIKE 'a%%' AND id=%s"
def test_insert_ignore():
    assert translate("INSERT OR IGNORE INTO counters VALUES(?,?)",("a",1))=="INSERT INTO counters VALUES(%s,%s) ON CONFLICT DO NOTHING"
def test_native_upsert():
    assert translate("INSERT INTO counters VALUES(?,1) ON CONFLICT(key) DO UPDATE SET count=count+1",("a",)).endswith("SET count=counters.count+1")
def test_reject_ddl_and_bad_binds():
    for q in ("PRAGMA table_info(tenants)","DROP TABLE tenants","ALTER TABLE tenants ADD COLUMN a TEXT"):
        with pytest.raises(ValueError):translate(q)
    with pytest.raises(ValueError):translate("SELECT ?")

    assert translate("INSERT INTO model_attempts(day,provider,attempts) VALUES(?,?,1) ON CONFLICT(day,provider) DO UPDATE SET attempts=attempts+1",("d","p")).endswith("SET attempts=model_attempts.attempts+1")
