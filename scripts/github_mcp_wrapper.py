"""
Stdio wrapper for GitHub MCP Server (D:\\GOAL\\scripts\\github_mcp_wrapper.py).

Resolves a GitHub token from GITHUB_PERSONAL_ACCESS_TOKEN or the official
`gh auth token` CLI keyring at runtime so no Personal Access Token is ever
stored in plaintext inside mcp_config.json or git-tracked files.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


def _find_gh_cli() -> Optional[str]:
    found = shutil.which("gh")
    if found:
        return found
    candidate = Path(r"C:\Program Files\GitHub CLI\gh.exe")
    return str(candidate) if candidate.exists() else None


def _find_github_mcp_server() -> Optional[str]:
    found = shutil.which("github-mcp-server")
    if found:
        return found
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        pkg_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if pkg_root.exists():
            matches = sorted(pkg_root.glob("GitHub.github-mcp-server*/github-mcp-server.exe"))
            if matches:
                return str(matches[0])
    return None


def _resolve_github_token() -> Optional[str]:
    env_token = os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN", "").strip()
    if env_token:
        return env_token
    gh_exe = _find_gh_cli()
    if not gh_exe:
        return None
    try:
        res = subprocess.run(
            [gh_exe, "auth", "token"],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        token = (res.stdout or "").strip()
        return token if res.returncode == 0 and token else None
    except Exception:
        return None


def main(argv: Optional[List[str]] = None) -> int:
    mcp_exe = _find_github_mcp_server()
    if not mcp_exe:
        sys.stderr.write(
            "github-mcp-server.exe not found. Install with: winget install GitHub.github-mcp-server\n"
        )
        return 1

    token = _resolve_github_token()
    if not token:
        sys.stderr.write(
            "GitHub authentication missing. Run 'gh auth login' in terminal, then retry.\n"
        )
        return 1

    env = os.environ.copy()
    env["GITHUB_PERSONAL_ACCESS_TOKEN"] = token
    extra_args = argv if argv is not None else sys.argv[1:]
    cmd = [mcp_exe, "stdio"] + (extra_args if extra_args else ["--toolsets=default,actions,code_security"])
    proc = subprocess.run(cmd, env=env, check=False)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
