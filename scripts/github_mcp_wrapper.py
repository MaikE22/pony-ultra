"""
Stdio wrapper for GitHub MCP Server (D:\\GOAL\\scripts\\github_mcp_wrapper.py).

Resolves a GitHub token from GITHUB_PERSONAL_ACCESS_TOKEN, GH_TOKEN, GITHUB_TOKEN,
or the official `gh auth token` CLI keyring at runtime so no Personal Access Token
is ever stored in plaintext inside mcp_config.json or git-tracked files.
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
    candidates = [
        Path(r"C:\Program Files\GitHub CLI\gh.exe"),
        Path(r"C:\Program Files (x86)\GitHub CLI\gh.exe"),
        Path.home() / ".local" / "bin" / "gh.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        lad = Path(local_app_data)
        candidates.append(lad / "Programs" / "GitHub CLI" / "gh.exe")
        candidates.append(lad / "Microsoft" / "WinGet" / "Links" / "gh.exe")
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def _find_github_mcp_server() -> Optional[str]:
    found = shutil.which("github-mcp-server")
    if found:
        return found
    direct_candidates = [
        Path.home() / ".local" / "bin" / "github-mcp-server.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        lad = Path(local_app_data)
        direct_candidates.append(lad / "Microsoft" / "WinGet" / "Links" / "github-mcp-server.exe")
        for cand in direct_candidates:
            if cand.is_file():
                return str(cand)
        pkg_root = lad / "Microsoft" / "WinGet" / "Packages"
        if pkg_root.exists():
            matches = sorted(pkg_root.glob("GitHub.github-mcp-server*/github-mcp-server.exe"))
            if matches:
                return str(matches[-1])
    else:
        for cand in direct_candidates:
            if cand.is_file():
                return str(cand)
    return None


def _resolve_github_token() -> Optional[str]:
    for env_key in ("GITHUB_PERSONAL_ACCESS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        env_token = os.environ.get(env_key, "").strip()
        if env_token:
            return env_token
    gh_exe = _find_gh_cli()
    if not gh_exe:
        return None
    try:
        run_kwargs = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": 5.0,
            "check": False,
        }
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        res = subprocess.run([gh_exe, "auth", "token"], **run_kwargs)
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
