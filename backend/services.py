import subprocess
import re

def list_services():
    """List all systemd services grouped by status"""
    result = subprocess.run(
        ['systemctl', 'list-units', '--type=service', '--all', '--no-pager', '--plain'],
        capture_output=True, text=True
    )

    services = []
    for line in result.stdout.splitlines():
        # Skip header lines
        if line.startswith('UNIT') or line.startswith('load'):
            continue
        if not line.strip():
            continue
            
        parts = line.split()
        if len(parts) >= 3:
            unit_name = parts[0]
            # Skip if it's a header-like entry
            if unit_name == 'UNIT':
                continue
                
            name = unit_name.replace('.service', '')
            load_state = parts[1]
            active_state = parts[2]

            # Get detailed info
            try:
                info = subprocess.run(
                    ['systemctl', 'show', name, '--property=ActiveState,UnitFileState,Description'],
                    capture_output=True, text=True
                )
                desc = ""
                enabled = "unknown"
                for line2 in info.stdout.splitlines():
                    if line2.startswith('Description='):
                        desc = line2.split('=', 1)[1]
                    elif line2.startswith('UnitFileState='):
                        enabled = line2.split('=', 1)[1]
            except:
                desc = ""
                enabled = "unknown"

            services.append({
                "name": name,
                "active": active_state,
                "load": load_state,
                "enabled": enabled,
                "description": desc
            })

    return services

def control_service(name: str, action: str):
    """Control a systemd service"""
    valid_actions = ['start', 'stop', 'restart', 'enable', 'disable']
    if action not in valid_actions:
        return {"ok": False, "message": f"Invalid action. Use: {valid_actions}"}

    try:
        result = subprocess.run(
            ['sudo', 'systemctl', action, f'{name}.service'],
            capture_output=True, text=True, timeout=10
        )

        if result.returncode == 0:
            return {"ok": True, "message": f"Successfully {action}ed {name}"}
        else:
            return {"ok": False, "message": result.stderr or f"Failed to {action} {name}"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "message": "Command timed out"}
    except Exception as e:
        return {"ok": False, "message": str(e)}
