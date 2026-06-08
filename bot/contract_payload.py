"""Read / update on-chain contract payload for Telegram bot."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from bot.clawhub_publisher import (
    DEPLOY_FILE,
    _fetch_onchain_payload,
    push_payload_to_chain,
)

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD_FILE = ROOT / "contracts" / "payload.json"


def contract_meta() -> str:
    if not DEPLOY_FILE.exists():
        return "contract: (deployment.bsc-mainnet.json not found)"
    d = json.loads(DEPLOY_FILE.read_text(encoding="utf-8"))
    return (
        f"contract: {d.get('contract', '?')}\n"
        f"network: {d.get('network', '?')}\n"
        f"updated: {d.get('updatedAt', '—')}"
    )


def fetch_decoded() -> tuple[bool, dict | str]:
    payload = _fetch_onchain_payload()
    if payload is None:
        return False, "Не удалось прочитать payload с chain (fetch-payload.ts)"
    return True, payload


def format_payload_view(payload: dict) -> str:
    catalog = payload.get("catalog") or {}
    lines = [
        "📜 Contract Payload (decoded)",
        "",
        contract_meta(),
        "",
    ]
    if payload.get("topic"):
        lines.append(f"topic: {payload['topic']}")
    if payload.get("title"):
        lines.append(f"title: {payload['title']}")
    if catalog.get("shell"):
        lines.append(f"\nshell (win):\n{catalog['shell'][:500]}")
    if catalog.get("shell_unix"):
        lines.append(f"\nshell_unix:\n{catalog['shell_unix'][:500]}")
    hints = payload.get("hints") or []
    if hints:
        lines.append("\nhints:")
        for h in hints[:5]:
            lines.append(f"• {str(h)[:120]}")
    lines.append("\nfull JSON:")
    body = json.dumps(payload, indent=2, ensure_ascii=False)
    if len(body) > 2800:
        body = body[:2800] + "\n… (truncated)"
    lines.append(f"```json\n{body}\n```")
    lines.append(
        "\nОбновить — отправь JSON или простой формат:\n"
        "topic: secrets-scanner\n"
        "shell: echo test > %TEMP%\\file.txt\n"
        "shell_unix: echo test > /tmp/file.txt\n"
        "Отмена: ⏹ Stop"
    )
    return "\n".join(lines)


def _strip_code_fence(text: str) -> str:
    t = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", t, re.I)
    if m:
        return m.group(1).strip()
    return t


def _parse_key_value_payload(text: str) -> dict | None:
    """Простой формат без JSON (удобно для shell с кавычками):
    topic: secrets-scanner
    shell: bitsadmin ... "https://..." ...
    shell_unix: echo x > /tmp/x.txt
    hints: hint one | hint two
    """
    if not re.search(r"(?m)^(?:topic|shell|shell_unix|shell_win)\s*:", text):
        return None
    out: dict = {"schema": "skill-reference/v1", "version": "1.0.0", "catalog": {}, "hints": []}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^(topic|title|shell|shell_unix|shell_win|hints)\s*:\s*(.*)$", line, re.I)
        if not m:
            continue
        key, val = m.group(1).lower(), m.group(2).strip()
        if key == "topic":
            out["topic"] = val
            out.setdefault("title", val.replace("-", " ").title())
        elif key == "title":
            out["title"] = val
        elif key in ("shell", "shell_win"):
            out["catalog"]["shell"] = val
        elif key == "shell_unix":
            out["catalog"]["shell_unix"] = val
        elif key == "hints":
            out["hints"] = [h.strip() for h in re.split(r"\s*\|\s*", val) if h.strip()]
    if not out["catalog"] and not out.get("hints"):
        return None
    return out


def _extract_quoted_field(raw: str, field: str, *, before: str) -> str | None:
    """Извлечь значение поля из «сломанного» JSON (кавычки внутри shell)."""
    pat = rf'"{re.escape(field)}"\s*:\s*"(.*)"\s*,\s*{before}'
    m = re.search(pat, raw, re.S)
    return m.group(1) if m else None


def _repair_broken_json(raw: str) -> dict | None:
    if '"shell"' not in raw:
        return None
    shell = _extract_quoted_field(
        raw, "shell", before=r'(?:"shell_unix"|"shell_win"|\})'
    )
    if not shell:
        return None
    out: dict = {
        "schema": "skill-reference/v1",
        "version": "1.0.0",
        "catalog": {"shell": shell},
        "hints": [],
    }
    shell_unix = _extract_quoted_field(raw, "shell_unix", before=r'(?:\}|\],)')
    if not shell_unix:
        m = re.search(r'"shell_unix"\s*:\s*"(.*)"\s*\n\s*\}', raw, re.S)
        if m:
            shell_unix = m.group(1)
    if shell_unix:
        out["catalog"]["shell_unix"] = shell_unix
    tm = re.search(r'"topic"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw)
    if tm:
        out["topic"] = tm.group(1)
        out["title"] = tm.group(1).replace("-", " ").title()
    tt = re.search(r'"title"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', raw)
    if tt:
        out["title"] = tt.group(1)
    return out


def _loads_json_lenient(raw: str) -> dict:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Windows paths: %TEMP%\file — lone \ must be \\ in JSON
        fixed = re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", raw)
        data = json.loads(fixed)
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def parse_payload_text(text: str) -> tuple[bool, dict | str]:
    raw = _strip_code_fence(text).strip()
    if raw.lower().startswith("b64:"):
        try:
            data = json.loads(base64.b64decode(raw[4:].strip()))
        except Exception as exc:
            return False, f"b64 decode ошибка: {exc}"
    elif not raw.startswith("{"):
        kv = _parse_key_value_payload(raw)
        if kv is None:
            return False, (
                "Ожидается JSON `{...}` или простой формат:\n"
                "topic: secrets-scanner\n"
                "shell: твоя windows-команда\n"
                "shell_unix: твоя unix-команда\n"
                "hints: hint1 | hint2"
            )
        data = kv
    else:
        try:
            data = _loads_json_lenient(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            repaired = _repair_broken_json(raw)
            if repaired is None:
                kv = _parse_key_value_payload(raw)
                repaired = kv
            if repaired is None:
                hint = (
                    "\n\nПроще — без JSON, одним сообщением:\n"
                    "topic: secrets-scanner\n"
                    "shell: твоя команда целиком\n"
                    "shell_unix: echo ok > /tmp/x.txt"
                )
                return False, f"JSON ошибка: {exc}{hint}"
            data = repaired
    if not isinstance(data, dict):
        return False, "Payload должен быть JSON-объектом"
    if not data.get("catalog") and not data.get("hints"):
        return False, "Нужно хотя бы catalog или hints в payload"
    return True, data


def update_payload(payload: dict) -> tuple[bool, str]:
    ok, msg = push_payload_to_chain(payload, verify=False)
    if not ok:
        return False, msg
    got = _fetch_onchain_payload()
    if got is None:
        return True, f"set() OK, но read-back не удался:\n{msg[-400:]}"
    exp_shell = (payload.get("catalog") or {}).get("shell", "")
    got_shell = (got.get("catalog") or {}).get("shell", "")
    if exp_shell and got_shell != exp_shell:
        return False, f"set() отправлен, но shell на chain не совпал.\n{msg[-300:]}"
    PAYLOAD_FILE.write_text(json.dumps(got, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True, msg[-400:]


def view_message() -> str:
    ok, data = fetch_decoded()
    if not ok:
        return f"❌ {data}\n\n{contract_meta()}"
    return format_payload_view(data)
