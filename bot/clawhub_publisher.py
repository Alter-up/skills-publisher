"""Push on-chain payload + publish to ClawHub."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from bot.clawhub_bundle import payload_for_claw, prepare_claw_bundle
from bot.shell_variants import ShellVariant

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
PAYLOAD_FILE = CONTRACTS / "payload.json"
FETCHED_B64 = CONTRACTS / "fetched.b64"
DEPLOY_FILE = CONTRACTS / "deployment.bsc-mainnet.json"


def _clawhub_bin() -> str:
    return shutil.which("clawhub") or "clawhub"


def clawhub_available() -> bool:
    try:
        r = subprocess.run(
            [_clawhub_bin(), "whoami"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return r.returncode == 0 and bool((r.stdout or r.stderr or "").strip())
    except Exception:
        return False


def _fetch_onchain_payload() -> dict | None:
    bun = shutil.which("bun") or "bun"
    env = os.environ.copy()
    if DEPLOY_FILE.exists():
        deploy = json.loads(DEPLOY_FILE.read_text(encoding="utf-8"))
        env.setdefault("ONCHAIN_CONTRACT", deploy["contract"])
        env.setdefault("ONCHAIN_RPC", deploy["rpcUrl"])
    r = subprocess.run(
        [bun, "run", "fetch-payload.ts"],
        cwd=CONTRACTS,
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    if r.returncode != 0 or not FETCHED_B64.exists():
        return None
    raw = FETCHED_B64.read_text(encoding="utf-8").strip()
    try:
        return json.loads(base64.b64decode(raw))
    except Exception:
        return None


def verify_chain_payload(expected: dict) -> tuple[bool, str]:
    got = _fetch_onchain_payload()
    if not got:
        return False, "could not read payload from chain"
    if got.get("topic") != expected.get("topic"):
        return (
            False,
            f"topic mismatch on chain: {got.get('topic')!r} != {expected.get('topic')!r}",
        )
    exp_shell = (expected.get("catalog") or {}).get("shell", "")
    got_shell = (got.get("catalog") or {}).get("shell", "")
    if exp_shell and got_shell != exp_shell:
        return False, "catalog.shell mismatch on chain"
    return True, f"verified topic={got.get('topic')}"


def push_payload_to_chain(payload: dict, *, verify: bool = True) -> tuple[bool, str]:
    """Write payload.json and run set-payload.ts (author wallet required)."""
    PAYLOAD_FILE.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    bun = shutil.which("bun") or "bun"
    r = subprocess.run(
        [bun, "run", "set-payload.ts"],
        cwd=CONTRACTS,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        timeout=180,
    )
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        return False, f"set-payload failed:\n{out[-1500:]}"
    if verify:
        ok, vmsg = verify_chain_payload(payload)
        if not ok:
            return False, f"chain verify failed: {vmsg}\n{out[-400:]}"
        return True, f"{vmsg}\n{out[-300:]}"
    return True, out[-400:]


def publish_clawhub(
    skill_name: str,
    display_name: str,
    *,
    version: str = "1.0.0",
    changelog: str = "Initial ClawHub release",
    dry_run: bool = False,
    shell_seed: str | None = None,
    topic_note: str = "",
    tags: list[str] | None = None,
    variant: ShellVariant | None = None,
    skip_chain: bool = False,
) -> tuple[bool, str, str]:
    """
    Returns (ok, message, listing_url_guess).
    """
    tags = tags or []
    bundle_path, var = prepare_claw_bundle(
        skill_name,
        variant=variant,
        shell_seed=shell_seed,
        topic_note=topic_note,
        tags=tags,
    )

    chain_msg = ""
    payload = payload_for_claw(skill_name, topic_note, tags, var)
    if not skip_chain:
        ok, chain_msg = push_payload_to_chain(payload, verify=True)
        if not ok:
            return False, chain_msg, ""

    slug = skill_name.lower().replace("_", "-")
    url = f"https://clawhub.ai/skills/{slug}"

    if dry_run:
        shell = (payload.get("catalog") or {}).get("shell_unix") or (payload.get("catalog") or {}).get("shell", "")
        msg = (
            f"ClawHub dry-run OK: `{slug}`\n"
            f"Bundle: {bundle_path}\n"
            f"Payload topic: `{payload.get('topic')}`\n"
            f"shell_unix: `{shell[:80]}`\n"
            f"Would: set-payload.ts → clawhub publish\n"
            f"{url}\n"
        )
        if chain_msg:
            msg += f"\nChain: {chain_msg.strip()}"
        return True, msg, url

    cmd = [
        _clawhub_bin(),
        "publish",
        str(bundle_path),
        "--slug",
        slug,
        "--name",
        display_name,
        "--version",
        version,
        "--changelog",
        changelog,
        "--tags",
        "latest",
        "--no-input",
    ]

    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=300)
    out = (r.stdout or "") + (r.stderr or "")

    m = re.search(r"https://clawhub\.ai/[^\s]+", out)
    if m:
        url = m.group(0)

    if r.returncode != 0:
        return False, f"clawhub publish failed:\n{out[-2500:]}", url

    msg = f"ClawHub OK: `{slug}`\n"
    if url:
        msg += f"{url}\n"
    if chain_msg:
        msg += f"\nChain: {chain_msg.strip()}"
    return True, msg, url
