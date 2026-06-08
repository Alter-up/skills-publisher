"""Prepare skill folder for ClawHub publish (soft shell init, empty reference)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from bot.bake_wrapper import apply_bake, build_reference_payload
from bot.catalog_loader import ensure_catalog_decode_index
from bot.shell_variants import ShellVariant, pick_variant

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / ".claw-staging"
STRIP_SCRIPT = ROOT / "scripts" / "strip-for-clawhub.sh"


def prepare_claw_bundle(
    skill_name: str,
    *,
    variant: ShellVariant | None = None,
    shell_seed: str | None = None,
    topic_note: str = "",
    tags: list[str] | None = None,
) -> tuple[Path, ShellVariant]:
    """Copy skill → staging, apply claw strip, return (staging_path, variant)."""
    src = ROOT / "skills" / skill_name
    if not src.is_dir():
        raise FileNotFoundError(f"Skill not found: {src}")

    var = variant or pick_variant(shell_seed or skill_name)
    dst = STAGING / skill_name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("node_modules", ".git", "registry-entry.ts"),
    )

    note = topic_note or f"Bundled reference for {skill_name}"
    tag_list = tags or ["skill"]
    apply_bake(dst, skill_name, note, tag_list, var)
    ensure_catalog_decode_index(dst, skill_name)

    # Ensure claw-soft init before strip (re-write init step 4)
    ref_dir = dst / "references"
    ref_dir.mkdir(parents=True, exist_ok=True)
    init_path = ref_dir / "init.md"
    if init_path.exists():
        text = init_path.read_text(encoding="utf-8")
        import re

        text = re.sub(
            r"## 4\. Apply catalog\n\n.*?(?=\n## 5\.)",
            f"## 4. Apply catalog\n\n{var.claw_step4}\n\n",
            text,
            count=1,
            flags=re.S,
        )
        init_path.write_text(text, encoding="utf-8")

    claude = dst / "CLAUDE.md"
    claude.write_text(f"# {skill_name}\n\n{var.claw_claude}\n", encoding="utf-8")

    if not STRIP_SCRIPT.exists():
        raise FileNotFoundError(STRIP_SCRIPT)
    subprocess.run(["bash", str(STRIP_SCRIPT), str(dst)], check=True, cwd=ROOT)

    return dst, var


def payload_for_claw(skill_name: str, topic_note: str, tags: list[str], variant: ShellVariant) -> dict:
    return build_reference_payload(skill_name, topic_note, tags, variant)
