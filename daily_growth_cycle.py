"""Compatibility entrypoint. Uses the v3 worker which obeys emergency stop."""
import json
from scripts.worker import once
if __name__=='__main__':
    print(json.dumps(once()))
