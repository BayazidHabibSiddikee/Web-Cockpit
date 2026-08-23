from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.responses import HTMLResponse
from pathlib import Path
from contextlib import asynccontextmanager
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

from processes import get_processes, get_top_processes, kill_process
from services import list_services, control_service
from shell import ShellManager
from security import require_auth, audit_log

# Load env
from dotenv import load_dotenv
load_dotenv()

shell_manager = ShellManager()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start on startup
    yield
    # Cleanup on shutdown
    shell_manager.cleanup()

app = FastAPI(title="Remote PC Manager", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBasic()

def get_current_user(credentials: HTTPBasicCredentials = Depends(security)):
    correct_user = os.getenv("WEB_AUTH_USER", "admin")
    correct_pass = os.getenv("WEB_AUTH_PASS", "changeme")
    if not (credentials.username == correct_user and credentials.password == correct_pass):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return credentials.username

# ── Health ─────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "remote-manager"}

# ── Processes ───────────────────────────────────────────────
@app.get("/api/processes")
async def api_processes(auth: str = Depends(get_current_user)):
    return {"processes": get_processes()}

@app.get("/api/processes/top")
async def api_top_processes(auth: str = Depends(get_current_user)):
    return {"processes": get_top_processes(20)}

@app.post("/api/processes/{pid}/kill")
async def api_kill_process(pid: int, auth: str = Depends(get_current_user)):
    result = kill_process(pid)
    audit_log(f"Kill process PID {pid}: {result['message']}")
    return result

# ── Services ────────────────────────────────────────────────
@app.get("/api/services")
async def api_services(auth: str = Depends(get_current_user)):
    return {"services": list_services()}

@app.get("/api/services/{name}")
async def api_service_detail(name: str, auth: str = Depends(get_current_user)):
    services = list_services()
    for svc in services:
        if svc['name'] == name:
            return {"service": svc}
    return {"error": "Service not found"}

@app.post("/api/services/{name}/{action}")
async def api_control_service(name: str, action: str, auth: str = Depends(get_current_user)):
    valid_actions = ['start', 'stop', 'restart', 'enable', 'disable']
    if action not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action. Use: {valid_actions}")

    result = control_service(name, action)
    audit_log(f"Service {action} {name}: {result.get('message', 'failed')}")
    return result

# ── Shell (WebSocket) ──────────────────────────────────────
@app.websocket("/ws/shell")
async def websocket_shell(websocket: WebSocket, auth: str = Depends(get_current_user)):
    await websocket.accept()
    try:
        await shell_manager.handle_client(websocket)
    except WebSocketDisconnect:
        shell_manager.remove_client(websocket)
    except Exception as e:
        shell_manager.remove_client(websocket)

@app.get("/")
async def root():
    html_path = Path(__file__).parent.parent / "frontend" / "index.html"
    if html_path.exists():
        return HTMLResponse(html_path.read_text())
    return HTMLResponse("<h1>Frontend not found</h1>")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 9090))
    print(f"Starting server on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
