"""Topic queue — curated by priority + advisor verdict."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
DEMAND_FILE = ROOT / "data" / "demand-topics.json"
STATE_FILE = ROOT / "data" / "bot-state.json"


@dataclass
class Topic:
    topic: str
    tags: list[str]
    competition: str
    note: str
    skill_name: str = ""
    category: str = "Development Tools"
    priority: int = 99
    verdict: str = "publish"
    advisor_score: int = 0
    description: str = ""
    skip_create: bool = False

    @property
    def triggers(self) -> str:
        if "use when" in self.description.lower():
            part = self.description.lower().split("use when", 1)[-1].strip().rstrip(".")
            return part
        return f"the user needs help with {self.topic.replace('-', ' ')}"


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:48] or "skill-helper"


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"used_topics": [], "published_skills": [], "skipped_existing": []}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def load_topics(*, include_skip_verdict: bool = False) -> list[Topic]:
    data = json.loads(DEMAND_FILE.read_text(encoding="utf-8"))
    skip_topics = {s["topic"] for s in data.get("skip", [])}
    out: list[Topic] = []

    for row in data.get("queue", []):
        topic_id = row["topic"]
        if topic_id in skip_topics:
            continue
        verdict = row.get("verdict", "publish")
        if not include_skip_verdict and verdict == "skip":
            continue
        out.append(
            Topic(
                topic=topic_id,
                tags=list(row.get("tags", [])),
                competition=row.get("competition", "medium"),
                note=row.get("note", topic_id),
                skill_name=row.get("skill_name") or _slug(topic_id),
                category=row.get("category", "Development Tools"),
                priority=int(row.get("priority", 99)),
                verdict=verdict,
                advisor_score=int(row.get("advisor_score", 0)),
                description=row.get("description", row.get("note", "")),
                skip_create=bool(row.get("skip_create", False)),
            )
        )

    out.sort(key=lambda t: (t.priority, -t.advisor_score))
    return out


def _resolve_skill_name(base: str, published: set[str]) -> str:
    name = base
    n = 0
    while name in published:
        n += 1
        name = f"{base}-{n}"
    return name


def next_topic(*, reuse_existing_skill: bool = False) -> Optional[Topic]:
    state = load_state()
    used = set(state.get("used_topics", []))
    published = set(state.get("published_skills", []))
    skipped_existing = set(state.get("skipped_existing", []))

    for t in load_topics():
        if t.topic in used or t.topic in skipped_existing:
            continue

        base_name = t.skill_name or _slug(t.topic)
        if reuse_existing_skill and (ROOT / "skills" / base_name).exists():
            t.skill_name = base_name
            return t

        t.skill_name = _resolve_skill_name(base_name, published)

        if t.skip_create and (ROOT / "skills" / t.skill_name).exists():
            skipped_existing.add(t.topic)
            state["skipped_existing"] = list(skipped_existing)
            save_state(state)
            continue

        if (ROOT / "skills" / t.skill_name).exists() and not t.skip_create:
            # collision — try suffixed name
            t.skill_name = _resolve_skill_name(t.skill_name, published | {t.skill_name})

        return t
    return None


def mark_topic_used(topic: Topic, skill_name: str) -> None:
    state = load_state()
    used = list(state.get("used_topics", []))
    if topic.topic not in used:
        used.append(topic.topic)
    published = list(state.get("published_skills", []))
    if skill_name not in published:
        published.append(skill_name)
    state["used_topics"] = used
    state["published_skills"] = published
    save_state(state)


def format_queue(limit: int = 10) -> str:
    state = load_state()
    used = set(state.get("used_topics", []))
    lines = ["📊 Очередь skills (curated, по priority):"]
    shown = 0
    for t in load_topics():
        if t.topic in used:
            continue
        tier = "🥇" if t.verdict == "publish" and t.priority <= 5 else "🥈" if t.verdict == "publish" else "🔧"
        score = f"{t.advisor_score}" if t.advisor_score else "—"
        lines.append(f"{tier} `{t.skill_name}` (score {score}, P{t.priority})")
        lines.append(f"   {t.note[:65]}")
        shown += 1
        if shown >= limit:
            break
    if shown == 0:
        lines.append("(пусто)")
    lines.append(f"\nИспользовано: {len(used)} | Skip list: {len(load_skip_list())} topics")
    return "\n".join(lines)


def load_skip_list() -> list[dict]:
    data = json.loads(DEMAND_FILE.read_text(encoding="utf-8"))
    return data.get("skip", [])
