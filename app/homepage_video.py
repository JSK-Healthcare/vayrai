"""Owner-approved, public, checksum-pinned VAYRAI homepage introduction.

Only the exact completed video can be imported. The temporary source URL is
supplied privately by the hosting environment; visitors use the local MP4.
"""
import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit
import tempfile
import httpx

SIZE = 8573312
SHA256 = "957b47b31767d8858c12a13d2b9515ad55f57095bd273c203bdd83831076798b"
SOURCE_PATH = "/aws_pacific/avatar_tmp/66cbd412d7714437b9e20a7e5eb50dee/605ae9bd82f00ba6ed44e95e9d6ebafb.mp4"
PUBLIC_PATH = "/static/vayrai-homepage-intro.mp4"
FILE = Path("/var/data/vayrai-public-media") / "vayrai-homepage-intro-v2.mp4"
_verified = False

def ready():
    try:
        return _verified and FILE.is_file() and FILE.stat().st_size == SIZE
    except OSError:
        return False

def _valid_file(path):
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == SHA256

def prepare():
    global _verified
    temp = None
    try:
        if _valid_file(FILE):
            _verified = True
            print("VAYRAI_HOMEPAGE_VIDEO verified=true source=persistent_disk bytes=" + str(SIZE), flush=True)
            return
        if os.getenv("APP_ENV") != "production":
            return
        url = os.getenv("VAYRAI_HOMEPAGE_VIDEO_IMPORT_URL", "")
        parsed = urlsplit(url)
        if not (parsed.scheme == "https" and parsed.netloc == "files2.heygen.ai" and parsed.path == SOURCE_PATH and parsed.query):
            print("VAYRAI_HOMEPAGE_VIDEO verified=false reason=source_not_configured", flush=True)
            return
        FILE.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=FILE.parent, prefix=".intro-", delete=False) as output:
            temp = Path(output.name)
            digest = hashlib.sha256()
            count = 0
            with httpx.Client(timeout=15.0, follow_redirects=False, trust_env=False) as client:
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    for chunk in response.iter_bytes(65536):
                        count += len(chunk)
                        if count > SIZE:
                            raise ValueError("unexpected size")
                        digest.update(chunk)
                        output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        if count != SIZE or digest.hexdigest() != SHA256:
            raise ValueError("checksum mismatch")
        os.replace(temp, FILE)
        temp = None
        _verified = True
        print("VAYRAI_HOMEPAGE_VIDEO verified=true source=import bytes=" + str(SIZE), flush=True)
    except Exception as exc:
        # Never log the signed import URL or raw upstream exception.
        _verified = False
        print("VAYRAI_HOMEPAGE_VIDEO verified=false reason=" + type(exc).__name__, flush=True)
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
