"""Start on boot: a systemd service on Linux and Raspberry Pi, a launchd agent on macOS. `reel-agents service install|uninstall|status`."""
import os, getpass, plistlib, shutil, subprocess, sys, tempfile
from pathlib import Path
from . import core

NAME = "reel-agents"
LABEL = "io.github.vineetjk.reel-agents"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"


def _path():
    return os.pathsep.join([str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"])


def _cwd(): return str(Path.home() if core.FROZEN else core.ROOT)  # a checkout runs `python -m reelagents` from its own folder


def _sh(*cmd, check=True):
    print("+", " ".join(map(str, cmd)))
    return subprocess.run([str(c) for c in cmd], check=check)


def _sudo_write(dest, text):
    with tempfile.NamedTemporaryFile("w", delete=False) as t: t.write(text)
    _sh("sudo", "install", "-m", "644", t.name, dest); os.unlink(t.name)


def linux_units():
    user, cmd = getpass.getuser(), " ".join(f'"{c}"' if " " in c else c for c in core.self_cmd("serve"))
    env = f"Environment=PATH={_path()}\nEnvironment=PYTHONUNBUFFERED=1\n" + (f"Environment=REEL_DATA={os.environ['REEL_DATA']}\n" if os.environ.get("REEL_DATA") else "")
    units = {NAME: f"""[Unit]
Description=Reel agents (setup page, Telegram bot and posting)
After=network-online.target
Wants=network-online.target
[Service]
User={user}
WorkingDirectory={_cwd()}
{env}ExecStart={cmd}
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
"""}
    if core.find_tool("Xtigervnc"):  # Claude's own screen, for /claude tasks that need a browser
        units["pi-desktop"] = f"""[Unit]
Description=Virtual desktop for Claude
[Service]
User={user}
ExecStart=/bin/bash "{core.ROOT / 'deploy/desktop.sh'}" {core.config()['assistant']['display']}
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
"""
        units[NAME] = units[NAME].replace("After=network-online.target", "After=network-online.target pi-desktop.service").replace("Wants=network-online.target", "Wants=network-online.target pi-desktop.service")
    return units


def mac_plist():
    logs = Path.home() / "Library/Logs"; logs.mkdir(parents=True, exist_ok=True)
    env = {"PATH": _path(), "PYTHONUNBUFFERED": "1", **({"REEL_DATA": os.environ["REEL_DATA"]} if os.environ.get("REEL_DATA") else {})}
    return {"Label": LABEL, "ProgramArguments": core.self_cmd("serve"), "RunAtLoad": True, "KeepAlive": True, "EnvironmentVariables": env,
            "WorkingDirectory": _cwd(), "StandardOutPath": str(logs / "reel-agents.log"), "StandardErrorPath": str(logs / "reel-agents.log")}


def install():
    if sys.platform == "darwin":
        PLIST.parent.mkdir(parents=True, exist_ok=True); PLIST.write_bytes(plistlib.dumps(mac_plist()))
        dom = f"gui/{os.getuid()}"
        _sh("launchctl", "bootout", f"{dom}/{LABEL}", check=False); _sh("launchctl", "bootstrap", dom, PLIST)
        print("Started. It starts again when you log in. Logs: ~/Library/Logs/reel-agents.log")
    elif shutil.which("systemctl"):
        units = linux_units()
        for n, text in units.items(): _sudo_write(f"/etc/systemd/system/{n}.service", text)
        _sh("sudo", "systemctl", "daemon-reload")
        for n in units: _sh("sudo", "systemctl", "enable", n)
        for n in units: _sh("sudo", "systemctl", "restart", n)
        print("Started. It starts again after every reboot. Logs: journalctl -u reel-agents -f")
    else:
        sys.exit("No systemd here. Start it yourself with: " + " ".join(core.self_cmd("serve")))


def uninstall():
    if sys.platform == "darwin":
        _sh("launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}", check=False); PLIST.unlink(missing_ok=True)
    elif shutil.which("systemctl"):
        for n in (NAME, "pi-desktop"):
            if Path(f"/etc/systemd/system/{n}.service").exists():
                _sh("sudo", "systemctl", "disable", "--now", n, check=False); _sh("sudo", "rm", "-f", f"/etc/systemd/system/{n}.service")
        _sh("sudo", "systemctl", "daemon-reload", check=False)
    print(f"Stopped and removed the service. Your settings and videos are still in {core.DATA}")


def status():
    if sys.platform == "darwin": _sh("launchctl", "print", f"gui/{os.getuid()}/{LABEL}", check=False)
    else: _sh("systemctl", "--no-pager", "status", NAME, check=False)
