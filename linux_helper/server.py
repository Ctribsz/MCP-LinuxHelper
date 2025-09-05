# SPDX-License-Identifier: MIT
from __future__ import annotations
import json, shlex, textwrap, os
from typing import TypedDict, Optional, List, Dict
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("linux-helper")

def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except Exception:
        return {}

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
ALIASES = _load_json(os.path.join(DATA_DIR, "pkg_aliases.json"))
HEUR = _load_json(os.path.join(DATA_DIR, "error_heuristics.json"))

def _read_os_release() -> Dict[str, str]:
    data: Dict[str, str] = {}
    try:
        for line in open("/etc/os-release", "r", encoding="utf-8"):
            if "=" in (line:=line.strip()):
                k,v = line.split("=",1); data[k]=v.strip().strip('"')
    except FileNotFoundError:
        pass
    return data

def _pm(id_like: str, distro_id: str) -> str:
    s = (id_like or "").lower() + " " + (distro_id or "").lower()
    if any(x in s for x in ["debian","ubuntu","linuxmint","pop","zorin","elementary"]): return "apt"
    if any(x in s for x in ["fedora","rhel","centos","rocky","almalinux"]): return "dnf"
    if any(x in s for x in ["arch","manjaro","endeavouros","garuda"]): return "pacman"
    if any(x in s for x in ["opensuse","suse"]): return "zypper"
    if "alpine" in s: return "apk"
    return "unknown"

class DetectDistroOut(TypedDict):
    distro: str
    version: str
    id_like: str
    packageManager: str

@mcp.tool()
def detect_distro() -> DetectDistroOut:
    osr = _read_os_release()
    return {
        "distro": osr.get("ID", osr.get("NAME","")),
        "version": osr.get("VERSION_ID",""),
        "id_like": osr.get("ID_LIKE",""),
        "packageManager": _pm(osr.get("ID_LIKE",""), osr.get("ID",""))
    }

class PlanOut(TypedDict):
    steps: List[str]
    commands: List[str]
    caveats: List[str]

@mcp.tool()
def plan_install(packageName: str, version: Optional[str]=None, extras: Optional[List[str]]=None) -> PlanOut:
    info = detect_distro(); pm = info["packageManager"]
    pkg = packageName.strip()
    alias = ALIASES.get(pkg, {}).get(pm, pkg)
    steps: List[str] = []; cmds: List[str] = []; caveats: List[str] = []
    if version: caveats.append(f"Version requested: {version} (check repo availability).")
    if extras: caveats.append(f"Extras: {', '.join(extras)} (verify exact names).")

    if pm=="apt":
        steps += ["Update indexes", f"Install {alias}", "Verify"]
        cmds  += ["sudo apt update",
                  f"sudo apt install -y {shlex.quote(alias)}" + (f" {' '.join(map(shlex.quote,extras))}" if extras else ""),
                  f"apt-cache policy {shlex.quote(alias)}"]
        caveats += ["If 'Unable to locate package': enable Universe, update indexes, or check EOL mirrors."]
    elif pm=="dnf":
        steps += ["Makecache", f"Install {alias}", "Verify"]
        cmds  += ["sudo dnf makecache -y",
                  f"sudo dnf install -y {shlex.quote(alias)}",
                  f"dnf info {shlex.quote(alias)}"]
    elif pm=="pacman":
        steps += ["Sync DB", f"Install {alias}", "Verify"]
        cmds  += ["sudo pacman -Sy",
                  f"sudo pacman -S --noconfirm --needed {shlex.quote(alias)}",
                  f"pacman -Qi {shlex.quote(alias)} || pacman -Ss {shlex.quote(alias)}"]
    elif pm=="zypper":
        steps += ["Refresh", f"Install {alias}", "Verify"]
        cmds  += ["sudo zypper refresh",
                  f"sudo zypper install -y {shlex.quote(alias)}",
                  f"zypper info {shlex.quote(alias)}"]
    elif pm=="apk":
        steps += ["Update", f"Install {alias}", "Verify"]
        cmds  += ["sudo apk update",
                  f"sudo apk add {shlex.quote(alias)}",
                  f"apk info -e {shlex.quote(alias)} || apk search {shlex.quote(alias)}"]
    else:
        caveats += ["Unknown package manager. Specify distro/PM."]

    return {"steps":steps, "commands":cmds, "caveats":caveats}

@mcp.tool()
def explain_error(stderr: str, context: Optional[str]=None):
    s = (stderr or "").lower()
    entry = next((e for e in HEUR.get("rules",[]) if any(p in s for p in e.get("patterns",[]))), None)
    if entry:
        return {
            "causes": entry.get("causes",[]),
            "checks": entry.get("checks",[]),
            "commands": entry.get("commands",[])
        }
    causes=[]; checks=[]; commands=[]
    if "unable to locate package" in s or "has no installation candidate" in s:
        causes+=["Outdated apt indexes", "Missing Universe repo", "Wrong codename/EOL"]
        checks+=["grep -v '^#' /etc/apt/sources.list", "apt-cache policy <pkg>"]
        commands+=["sudo apt update", "sudo add-apt-repository universe", "apt-cache madison <pkg>"]
    elif "no match for argument" in s:
        causes+=["Repo disabled or metadata stale (dnf)"]
        checks+=["dnf repolist", "dnf search <pkg>"]
        commands+=["sudo dnf makecache -y", "dnf info <pkg>"]
    elif "target not found" in s:
        causes+=["Pacman DB out of sync or repo disabled"]
        checks+=["pacman -Ss <pkg>"]
        commands+=["sudo pacman -Sy", "sudo pacman -S archlinux-keyring"]
    else:
        causes+=["Unrecognized error; need more context"]
        checks+=["Share distro/version and PM"]
        commands+=["echo 'paste full error'"]
    return {"causes":causes,"checks":checks,"commands":commands}

QA = _load_json(os.path.join(DATA_DIR, "quick_answers.json"))

@mcp.tool()
def quick_answer(key: str):
    """
    Return a pre-baked answer array for quick demos.
    """
    out = QA.get(key)
    return out or []

if __name__ == "__main__":
    mcp.run()
