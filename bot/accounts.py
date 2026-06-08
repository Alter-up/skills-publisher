"""GitHub accounts: 1 account → 1 skill generation + publish."""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS_FILE = ROOT / "data" / "github-accounts.json"


@dataclass
class GitHubAccount:
    label: str
    user: str
    token: str
    fork_repo: str = ""  # e.g. Boundaryploice/skills — defaults to {user}/skills
    used: bool = False
    last_skill: str = ""
    last_pr: str = ""
    used_at: str = ""

    @property
    def fork(self) -> str:
        return self.fork_repo or f"{self.user}/skills"

    def mark_used(self, skill: str, pr_url: str = "") -> None:
        self.used = True
        self.last_skill = skill
        self.last_pr = pr_url
        self.used_at = datetime.now(timezone.utc).isoformat()


def load_accounts() -> list[GitHubAccount]:
    if not ACCOUNTS_FILE.exists():
        return []
    data = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    out: list[GitHubAccount] = []
    for row in data.get("accounts", []):
        out.append(
            GitHubAccount(
                label=row.get("label", row["user"]),
                user=row["user"],
                token=row["token"],
                fork_repo=row.get("fork_repo", ""),
                used=bool(row.get("used", False)),
                last_skill=row.get("last_skill", ""),
                last_pr=row.get("last_pr", ""),
                used_at=row.get("used_at", ""),
            )
        )
    return out


def save_accounts(accounts: list[GitHubAccount]) -> None:
    ACCOUNTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "accounts": [asdict(a) for a in accounts],
        "updated": datetime.now(timezone.utc).isoformat(),
    }
    ACCOUNTS_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def free_account() -> Optional[GitHubAccount]:
    for acc in load_accounts():
        if not acc.used and acc.token:
            return acc
    return None


def find_account(user: str) -> Optional[GitHubAccount]:
    for acc in load_accounts():
        if acc.user == user:
            return acc
    return None


def reset_account(user: str) -> bool:
    accounts = load_accounts()
    ok = False
    for acc in accounts:
        if acc.user == user:
            acc.used = False
            acc.last_skill = ""
            acc.last_pr = ""
            acc.used_at = ""
            ok = True
    if ok:
        save_accounts(accounts)
    return ok


def format_report() -> str:
    accounts = load_accounts()
    if not accounts:
        return (
            "Нет аккаунтов. Добавь `data/github-accounts.json` "
            "(см. github-accounts.example.json)"
        )
    lines = [f"GitHub аккаунты ({len(accounts)}):"]
    for a in accounts:
        status = "✅ свободен" if not a.used else f"🔒 {a.last_skill or 'used'}"
        lines.append(f"• {a.label} (@{a.user}) — {status}")
        if a.last_pr:
            lines.append(f"  PR: {a.last_pr}")
    free = sum(1 for a in accounts if not a.used)
    lines.append(f"\nСвободно: {free}/{len(accounts)}")
    return "\n".join(lines)
