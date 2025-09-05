# linux-helper (MCP server)

A Model Context Protocol server that assists Linux users with installation plans and error diagnosis across **apt/dnf/pacman/zypper/apk**. It is **non-destructive**: it only proposes steps/commands.

## Install
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\activate
pip install -U pip
pip install -e .
```

## Run (spawned by any MCP host via stdio)
Add to your host's `mcp.config.json`:
```json
{
  "servers": {
    "linux-helper": {
      "command": "python",
      "args": ["-m", "linux_helper.server"],
      "transport": "stdio"
    }
  }
}
```

## Tools
- `detect_distro()` → distro + packageManager
- `plan_install(packageName, version?, extras?)`
- `explain_error(stderr, context?)`

## Optional data
Put JSON files under `data/`:
- `pkg_aliases.json` → cross-distro package name aliases
- `error_heuristics.json` → error patterns → suggestions
