import psutil
import os

def get_processes():
    """Get all processes with resource usage"""
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info', 'status', 'create_time']):
        try:
            p = proc.info
            processes.append({
                "pid": p['pid'],
                "name": p['name'][:25],
                "cpu": round(p['cpu_percent'], 1),
                "rss": p['memory_info'].rss,
                "status": p['status'],
                "threads": psutil.Process(p['pid']).num_threads() if p['pid'] != os.getpid() else 0
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return processes

def get_top_processes(limit=20):
    """Get top processes by CPU or memory"""
    all_procs = get_processes()
    # Sort by CPU first, then memory
    sorted_procs = sorted(all_procs, key=lambda x: (x['cpu'], x['rss']), reverse=True)
    return sorted_procs[:limit]

def kill_process(pid):
    """Kill a process by PID"""
    try:
        proc = psutil.Process(pid)
        proc.terminate()
        return {"ok": True, "message": f"Sent SIGTERM to PID {pid}"}
    except psutil.NoSuchProcess:
        return {"ok": False, "message": f"PID {pid} not found"}
    except psutil.AccessDenied:
        return {"ok": False, "message": "Permission denied"}
