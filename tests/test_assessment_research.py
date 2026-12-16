import pytest
from app import assessment_research as ar

def test_private_or_mixed_dns_rejected(monkeypatch):
    import socket
    def records(*args):return [(socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443)),(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443))]
    monkeypatch.setattr(ar.socket,"getaddrinfo",records)
    with pytest.raises(ValueError):ar.public_ipv4("example.com")

def test_global_ip_pinned(monkeypatch):
    import socket
    monkeypatch.setattr(ar.socket,"getaddrinfo",lambda *a:[(socket.AF_INET,socket.SOCK_STREAM,6,"",("8.8.8.8",443))])
    assert ar.public_ipv4("example.com")=="8.8.8.8"

def test_extract_public_metadata_only():
    p=ar.Evidence()
    p.feed('<title>Medical devices</title><meta name="description" content="Supplies clinics"><script>ignore this</script><h1>For healthcare buyers</h1>')
    assert p.result()=={"title":"Medical devices","description":"Supplies clinics","heading":"For healthcare buyers","sections":[],"calls_to_action":[]}

def test_public_topics_and_calls_to_action():
    p=ar.Evidence()
    p.feed('<h2>Medical software</h2><a href="/demo">Request a demo</a><a href="/about">About</a>')
    assert p.result()["sections"]==["Medical software"]
    assert p.result()["calls_to_action"]==["Request a demo"]
