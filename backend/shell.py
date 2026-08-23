import pty
import os
import select
import subprocess
import asyncio
from collections import defaultdict

class ShellManager:
    def __init__(self):
        self.clients = {}
        self.pty_map = {}

    async def handle_client(self, websocket):
        """Handle a WebSocket client connection"""
        client_id = id(websocket)
        self.clients[client_id] = websocket

        # Create PTY
        master_fd, slave_fd = pty.openpty()
        self.pty_map[client_id] = master_fd

        # Start shell process
        process = subprocess.Popen(
            ['/bin/bash', '--login'],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            close_fds=True
        )
        os.close(slave_fd)

        # Store process
        self.clients[client_id + '_process'] = process

        try:
            while True:
                # Read from PTY
                ready, _, _ = select.select([master_fd], [], [], 0.1)
                if ready:
                    try:
                        data = os.read(master_fd, 4096)
                        if data:
                            await websocket.send_text(data.decode('utf-8', errors='replace'))
                    except (OSError, ValueError):
                        break

                # Check if process is still alive
                if process.poll() is not None:
                    break

        except Exception as e:
            print(f"Shell error: {e}")
        finally:
            # Cleanup
            os.close(master_fd)
            if process.poll() is None:
                process.terminate()
            del self.clients[client_id]
            del self.pty_map[client_id]
            del self.clients[client_id + '_process']

    def remove_client(self, websocket):
        """Remove a disconnected client"""
        client_id = id(websocket)
        if client_id in self.clients:
            del self.clients[client_id]
        if client_id + '_process' in self.clients:
            proc = self.clients[client_id + '_process']
            if proc.poll() is None:
                proc.terminate()
            del self.clients[client_id + '_process']
        if client_id in self.pty_map:
            try:
                os.close(self.pty_map[client_id])
            except:
                pass
            del self.pty_map[client_id]

    def cleanup(self):
        """Cleanup all clients on shutdown"""
        for client_id in list(self.clients.keys()):
            if '_process' not in client_id and client_id != 'process':
                proc = self.clients.get(client_id + '_process')
                if proc and proc.poll() is None:
                    proc.terminate()
        self.clients.clear()
        self.pty_map.clear()
