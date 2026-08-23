import os
from datetime import datetime
from pathlib import Path

AUDIT_LOG = Path(os.path.expanduser(os.getenv("AUDIT_LOG", "~/.local/share/remote-manager/audit.log")))

def audit_log(message: str):
    """Log an action to audit file"""
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}\n"
    with open(AUDIT_LOG, 'a') as f:
        f.write(log_entry)
    print(f"AUDIT: {message}")

def require_auth(username: str):
    """Simple auth check"""
    if not username:
        return False
    return True
