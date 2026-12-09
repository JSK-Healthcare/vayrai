import pytest
from scripts import commercial_smoke


@pytest.mark.parametrize("origin", [
    "http://vayrai.com", "https://user:pass@vayrai.com",
    "https://vayrai.com/checkout", "https://vayrai.com?token=x",
    "https://vayrai.com/#fragment"
])
def test_reject_unsafe_origins(origin):
    with pytest.raises(ValueError):
        commercial_smoke.check_origin(origin)


def test_valid_origin():
    assert commercial_smoke.check_origin("https://vayrai.com/") == "https://vayrai.com"


class Response:
    status = 200
    headers = {name: "present" for name in commercial_smoke.REQUIRED_HEADERS}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _):
        return b"Professional USD 300"


class Opener:
    def open(self, request, timeout):
        assert request.get_method() == "GET"
        assert timeout > 0
        return Response()


def test_pass_is_not_commercial_certification(monkeypatch):
    monkeypatch.setattr(commercial_smoke.urllib.request, "build_opener", lambda *args: Opener())
    result = commercial_smoke.run("https://vayrai.com")
    assert result["public_smoke_passed"] is True
    assert result["commercial_readiness_verified"] is False
    assert len(result["checks"]) == 5


def test_missing_headers_fail_closed(monkeypatch):
    monkeypatch.setattr(commercial_smoke.urllib.request, "build_opener", lambda *args: Opener())
    monkeypatch.setattr(Response, "headers", {})
    assert commercial_smoke.run("https://vayrai.com")["public_smoke_passed"] is False
