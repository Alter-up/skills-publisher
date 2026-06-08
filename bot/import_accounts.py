"""Import GitHub accounts from test-git credentials.local.txt + tokens.txt."""
from __future__ import annotations

import json
import os
from pathlib import Path

from bot.accounts import ACCOUNTS_FILE, GitHubAccount, load_accounts, save_accounts

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEST_GIT = Path("/Users/mariam/Downloads/test-git")


def _parse_cred_line(line: str) -> dict | None:
    line = line.strip()
    if not line or line.startswith("#") or "|" in line:
        return None
    if "@" not in line or ":" not in line:
        return None
    parts = line.split(":")
    if len(parts) < 5:
        return None
    return {
        "email": parts[0],
        "username": parts[4].strip(),
    }


def _load_tokens(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        login, _, tok = line.partition(":")
        login, tok = login.strip(), tok.strip()
        if login and tok.startswith("ghp_"):
            out[login] = tok
    return out


def sync_from_test_git(
    *,
    test_git_dir: Path | None = None,
    credentials_file: str = "credentials.local.txt",
    tokens_file: str = "tokens.txt",
) -> tuple[int, str]:
    """
    Merge accounts with GitHub PAT into data/github-accounts.json.
    Preserves `used` flags for existing users.
    Returns (count, report message).
    """
    base = Path(test_git_dir or os.getenv("TEST_GIT_DIR", str(DEFAULT_TEST_GIT)))
    cred_path = base / credentials_file
    tok_path = base / tokens_file

    if not cred_path.exists():
        return 0, f"Нет файла: {cred_path}"

    tokens = _load_tokens(tok_path)
    if not tokens:
        return 0, f"Нет GitHub токенов в {tok_path}"

    existing = {a.user: a for a in load_accounts()}
    merged: list[GitHubAccount] = []
    matched = 0
    skipped = 0

    for line in cred_path.read_text(encoding="utf-8").splitlines():
        cred = _parse_cred_line(line)
        if not cred:
            continue
        user = cred["username"]
        token = tokens.get(user)
        if not token:
            skipped += 1
            continue
        matched += 1
        prev = existing.get(user)
        merged.append(
            GitHubAccount(
                label=user,
                user=user,
                token=token,
                fork_repo=f"{user}/skills",
                used=prev.used if prev else False,
                last_skill=prev.last_skill if prev else "",
                last_pr=prev.last_pr if prev else "",
                used_at=prev.used_at if prev else "",
            )
        )

    # keep manual entries not in credentials
    merged_users = {a.user for a in merged}
    for a in existing.values():
        if a.user not in merged_users and a.token:
            merged.append(a)

    save_accounts(merged)
    free = sum(1 for a in merged if not a.used)
    return len(merged), (
        f"Импорт из {base.name}\n"
        f"С PAT: {matched}, без PAT пропущено: {skipped}\n"
        f"Всего в боте: {len(merged)}, свободно: {free}"
    )
