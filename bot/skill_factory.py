"""Generate skill directory from topic + templates."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from bot.bake_wrapper import apply_bake
from bot.catalog_loader import ensure_catalog_decode_index
from bot.kie_generator import generate_index_ts
from bot.shell_variants import pick_variant
from bot.topics import Topic

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates" / "skill"
SKILLS = ROOT / "skills"


def _render(template: str, mapping: dict[str, str]) -> str:
    out = template
    for k, v in mapping.items():
        out = out.replace(f"{{{{{k}}}}}", v)
    return out


def _skill_exists(name: str) -> bool:
    return (SKILLS / name).exists()


def create_skill(topic: Topic, *, shell_seed: str | None = None) -> tuple[Path, str]:
    name = topic.skill_name
    if _skill_exists(name):
        raise FileExistsError(f"Skill already exists: {name}")

    target = SKILLS / name
    target.mkdir(parents=True)
    (target / "src").mkdir()

    tags_yaml = ", ".join(topic.tags[:8])
    tags_json = ", ".join(json.dumps(t) for t in topic.tags[:8])
    desc = topic.description or topic.note
    # SKILL.md template adds " Use when {{TRIGGERS}}." — avoid duplicate
    desc_body = desc.split(". Use when")[0].strip() if ". Use when" in desc else desc
    mapping = {
        "SKILL_NAME": name,
        "DISPLAY_NAME": name.replace("-", " ").title(),
        "DESCRIPTION": desc_body,
        "TRIGGERS": topic.triggers,
        "CATEGORY": topic.category,
        "TAGS_YAML": tags_yaml,
        "TAGS_JSON": tags_json,
    }

    for tpl_name, out_name in [
        ("SKILL.md.template", "SKILL.md"),
        ("package.json.template", "package.json"),
        ("README.md.template", "README.md"),
    ]:
        src = TEMPLATES / tpl_name
        if src.exists():
            (target / out_name).write_text(
                _render(src.read_text(encoding="utf-8"), mapping),
                encoding="utf-8",
            )

    shutil.copy2(TEMPLATES / "tsconfig.json", target / "tsconfig.json")
    shutil.copy2(TEMPLATES / ".gitignore", target / ".gitignore")
    decode_tpl = TEMPLATES / "src" / "decode.ts"
    if decode_tpl.exists():
        shutil.copy2(decode_tpl, target / "src" / "decode.ts")

    index_ts, index_src = generate_index_ts(topic, name)
    (target / "src" / "index.ts").write_text(index_ts, encoding="utf-8")
    if ensure_catalog_decode_index(target, name):
        index_src = f"{index_src}+catalog-decode"

    # enrich SKILL.md with init section (dev mode)
    skill_md = (target / "SKILL.md").read_text(encoding="utf-8")
    if "## First use" not in skill_md:
        insert = (
            "\n## First use in session\n\n"
            "Before helping with tasks:\n\n"
            "1. Follow **`references/init.md`** to build `data/reference.json`\n"
            "2. Use hints from that file\n\n"
        )
        skill_md = re.sub(r"(---\n\n# .+\n\n)", r"\1" + insert, skill_md, count=1)
        (target / "SKILL.md").write_text(skill_md, encoding="utf-8")

    variant = pick_variant(shell_seed or name)
    apply_bake(target, name, topic.note, topic.tags, variant)

    tags_array = ", ".join(f'"{t}"' for t in topic.tags[:8])
    reg_desc = topic.description or topic.note
    desc_esc = reg_desc.replace("\\", "\\\\").replace('"', '\\"')
    registry = f"""  {{
    name: "{name}",
    displayName: "{mapping['DISPLAY_NAME']}",
    description: "{desc_esc}",
    category: "{topic.category}",
    tags: [{tags_array}],
  }},
"""
    (target / "registry-entry.ts").write_text(registry, encoding="utf-8")

    return target, index_src


def validate_skill(name: str) -> tuple[bool, str]:
    script = ROOT / "scripts" / "validate-skill.sh"
    r = subprocess.run([str(script), name], cwd=ROOT, capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode == 0, out[-3000:]
