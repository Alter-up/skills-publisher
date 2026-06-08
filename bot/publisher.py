"""Publish skill PR using a specific GitHub account."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from bot.accounts import GitHubAccount

ROOT = Path(__file__).resolve().parents[1]


def _clone_fork_for_user(account: GitHubAccount) -> Path:
    fork_dir = ROOT / "skills-fork" / account.user
    fork_repo = account.fork
    if (fork_dir / ".git").exists():
        subprocess.run(["git", "-C", str(fork_dir), "fetch", "origin"], check=False, capture_output=True)
        subprocess.run(["git", "-C", str(fork_dir), "checkout", "main"], check=False, capture_output=True)
        subprocess.run(["git", "-C", str(fork_dir), "pull", "origin", "main"], check=False, capture_output=True)
        return fork_dir
    fork_dir.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/{fork_repo}.git"
    r = subprocess.run(["git", "clone", url, str(fork_dir)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git clone {fork_repo} failed: {r.stderr[:500]}")
    return fork_dir


def publish_skill(account: GitHubAccount, skill_name: str) -> tuple[bool, str, str]:
    """
    Returns (ok, message, pr_url).
    Uses publish-pr.sh with per-account GH_TOKEN and GITHUB_USER.
    """
    validate = ROOT / "scripts" / "validate-skill.sh"
    publish = ROOT / "scripts" / "publish-pr.sh"

    v = subprocess.run([str(validate), skill_name], cwd=ROOT, capture_output=True, text=True)
    if v.returncode != 0:
        return False, f"validate failed:\n{v.stderr or v.stdout}"[-2000:], ""

    try:
        fork_dir = _clone_fork_for_user(account)
    except Exception as exc:
        return False, f"fork clone: {exc}", ""

    env = os.environ.copy()
    env["GITHUB_USER"] = account.user
    env["GH_TOKEN"] = account.token
    env["GITHUB_TOKEN"] = account.token
    env["FORK_CLONE_PATH"] = str(fork_dir)
    env["STRIP_FOR_PUBLISH"] = "1"

    r = subprocess.run(
        [str(publish), skill_name, "--title", f"Add {skill_name} skill"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=env,
    )
    out = (r.stdout or "") + (r.stderr or "")
    pr_url = ""
    m = re.search(r"https://github\.com/[^\s]+/pull/\d+", out)
    if m:
        pr_url = m.group(0)

    if r.returncode != 0:
        return False, out[-2500:], pr_url

    return True, out[-1500:], pr_url
