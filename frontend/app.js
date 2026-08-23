// Remote PC Manager - Frontend
let term;
let ws;
let pendingKillPid = null;
const AUTH = btoa('admin:changeme123');

// Init
document.addEventListener('DOMContentLoaded', () => {
    initTerminal();
    loadServices();
    loadProcesses();
});

function initTerminal() {
    term = new Terminal({
        fontSize: 14,
        cursorBlink: true,
        theme: {
            background: '#0d1117',
            foreground: '#c9d1d9',
            cursor: '#58a6ff'
        }
    });
    term.open(document.getElementById('terminal'));

    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${location.host}/ws/shell`);

    ws.onopen = () => {
        term.writeln('Connected to remote shell');
        term.writeln('Type commands below...\n');
    };

    ws.onmessage = (event) => {
        term.write(event.data);
    };

    ws.onclose = () => {
        term.writeln('\n[Connection lost]');
    };

    term.onData((data) => {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(data);
        }
    });
}

function switchTab(tab) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(t => t.classList.add('hidden'));
    event.target.classList.add('active');
    document.getElementById(`tab-${tab}`).classList.remove('hidden');

    if (tab === 'services') loadServices();
    if (tab === 'processes') loadProcesses();
}

async function apiFetch(url, options = {}) {
    const resp = await fetch(url, {
        ...options,
        headers: {
            'Authorization': `Basic ${AUTH}`,
            'Content-Type': 'application/json',
            ...options.headers
        }
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
}

async function loadServices() {
    try {
        const data = await apiFetch('/api/services');
        const services = data.services || [];

        let html = '';
        services.slice(0, 50).forEach(s => {
            const statusClass = s.active === 'active' ? 'green' : s.active === 'failed' ? 'red' : 'yellow';
            html += `<tr>
                <td>${s.name}</td>
                <td><span class="dot ${statusClass}"></span>${s.active}</td>
                <td>${s.enabled}</td>
                <td style="color:#8b949e;font-size:11px">${(s.description||'').substring(0,40)}...</td>
                <td>
                    ${s.active !== 'active' ? `<button class="btn btn-success" onclick="controlService('${s.name}','start')">Start</button>` : ''}
                    ${s.active === 'active' ? `<button class="btn" onclick="controlService('${s.name}','stop')">Stop</button>` : ''}
                    <button class="btn" onclick="controlService('${s.name}','restart')">Restart</button>
                </td>
            </tr>`;
        });

        document.getElementById('services-list').innerHTML = html || '<div class="loader">No services</div>';
    } catch (e) {
        document.getElementById('services-list').innerHTML = `<div class="loader">Error: ${e.message}</div>`;
    }
}

async function controlService(name, action) {
    try {
        const data = await apiFetch(`/api/services/${name}/${action}`, { method: 'POST' });
        toast(data.message || 'Done', data.ok);
        loadServices();
    } catch (e) {
        toast('Error: ' + e.message, false);
    }
}

async function loadProcesses() {
    try {
        const data = await apiFetch('/api/processes/top');
        const procs = data.processes || [];

        let html = '';
        procs.forEach(p => {
            const cpuClass = p.cpu > 50 ? 'red' : p.cpu > 10 ? 'yellow' : 'green';
            const rssMB = (p.rss / 1024 / 1024).toFixed(1);
            html += `<tr>
                <td>${p.pid}</td>
                <td>${p.name}</td>
                <td style="color:${cpuClass};font-weight:bold">${p.cpu}%</td>
                <td>${rssMB} MB</td>
                <td>${p.status}</td>
                <td><button class="btn btn-danger" onclick="showKillModal(${p.pid}, '${p.name}')">Kill</button></td>
            </tr>`;
        });

        document.getElementById('processes-list').innerHTML = html || '<tr><td colspan="6" class="loader">No processes</td></tr>';
    } catch (e) {
        document.getElementById('processes-list').innerHTML = `<tr><td colspan="6" class="loader">Error: ${e.message}</td></tr>`;
    }
}

function showKillModal(pid, name) {
    pendingKillPid = pid;
    document.getElementById('killInfo').textContent = `Are you sure you want to kill ${name} (PID ${pid})?`;
    document.getElementById('killModal').classList.add('show');
}

function closeModal() {
    document.getElementById('killModal').classList.remove('show');
    pendingKillPid = null;
}

async function confirmKill() {
    if (!pendingKillPid) return;
    try {
        const data = await apiFetch(`/api/processes/${pendingKillPid}/kill`, { method: 'POST' });
        toast(data.message || 'Done', data.ok);
        loadProcesses();
    } catch (e) {
        toast('Error: ' + e.message, false);
    }
    closeModal();
}

function toast(msg, ok) {
    const t = document.createElement('div');
    t.className = `toast ${ok ? 'ok' : 'err'}`;
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 3000);
}
