# Remote PC Manager

Web-based remote management tool for Arch Linux with Telegram bot integration.

## Features

- **Web Terminal**: Real bash shell via WebSocket (xterm.js)
- **Process Manager**: View & kill processes
- **Service Manager**: Control systemd services
- **Telegram Bot**: Remote control from phone
- **Secure**: Tailscale + HTTP Basic Auth

## Quick Start

```bash
# Start server
cd ~/remote-manager && python3 backend/main.py

# Or with systemd
systemctl --user start remote-manager

# Access web UI
open http://localhost:9090
# Login: admin / changeme123
```

## Telegram Bot

```bash
# Install bot
pip install python-telegram-bot

# Run bot
cd ~/remote-manager && python3 bot/bot.py

# Commands
/ps          - Top processes
/services    - List services  
/shell <cmd> - Run command
/kill <pid>  - Kill process
/restart <svc> - Restart service
```

## Security

- Web UI requires auth (admin/changeme123)
- Telegram bot whitelists your user ID
- Use Tailscale for remote access (no public ports)

## Files

```
remote-manager/
├── backend/
│   ├── main.py      - FastAPI server
│   ├── processes.py - Process monitoring
│   ├── services.py  - Systemd control
│   └── shell.py     - PTY terminal
├── frontend/
│   ├── index.html   - Dashboard UI
│   └── app.js       - Frontend logic
├── bot/
│   └── bot.py       - Telegram bot
└── .env             - Configuration
```
