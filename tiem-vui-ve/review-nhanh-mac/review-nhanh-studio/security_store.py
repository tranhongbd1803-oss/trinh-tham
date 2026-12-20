"""Bao mat cuc bo cho Review Nhanh Studio tren macOS."""
import json
import os
import re
from pathlib import Path

KEYRING_SERVICE = "ReviewNhanhStudio"
KEYRING_ACCOUNT = "GeminiApiKey"


def load_json_config(config_path: Path) -> dict:
    try:
        if config_path.is_file():
            return json.loads(config_path.read_text(encoding="utf-8-sig"))
    except Exception:
        pass
    return {}


def save_json_config(config_path: Path, cfg: dict) -> None:
    tmp_p = config_path.with_suffix(".tmp")
    tmp_p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_p, config_path)


def _get_keyring():
    try:
        import keyring
        return keyring
    except Exception as exc:
        raise RuntimeError("Thieu thu vien Keychain. Hay chay lai Cai-dat-Mac.command.") from exc


def migrate_and_get_api_key(config_path: Path) -> str:
    cfg = load_json_config(config_path)
    legacy_plain = (cfg.get("gemini_api_key") or "").strip()
    if legacy_plain:
        set_stored_api_key(config_path, legacy_plain)
        return legacy_plain
    try:
        return (_get_keyring().get_password(KEYRING_SERVICE, KEYRING_ACCOUNT) or "").strip()
    except Exception:
        return ""


def set_stored_api_key(config_path: Path, new_key: str) -> None:
    cfg = load_json_config(config_path)
    cfg.pop("gemini_api_key", None)
    cfg.pop("gemini_api_key_dpapi", None)
    clean = (new_key or "").strip()
    keyring = _get_keyring()
    if clean:
        keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, clean)
        cfg["key_storage"] = "macos_keychain"
    else:
        try:
            keyring.delete_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        except Exception:
            pass
        cfg["key_storage"] = "none"
    save_json_config(config_path, cfg)


def mask_key(k: str) -> str:
    clean = (k or "").strip()
    return f"{clean[:6]}...{clean[-4:]}" if len(clean) > 12 else ("***" if clean else "")


def redact_secrets(text: str, *secrets: str) -> str:
    out = str(text or "")
    for secret in secrets:
        if secret and len(secret.strip()) >= 8:
            out = out.replace(secret.strip(), "[REDACTED_KEY]")
    out = re.sub(r"(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,})", "[REDACTED_KEY]", out)
    out = re.sub(r"([?&]key=)[^&\s\"']+", r"\1[REDACTED_KEY]", out, flags=re.IGNORECASE)
    return out


VALID_SESSION_RE = re.compile(r"^[a-zA-Z0-9_-]{4,32}$")


def sanitize_session_id(sid: str) -> str:
    value = (sid or "").strip()
    if VALID_SESSION_RE.match(value):
        return value
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", value)[:32]
    return cleaned if len(cleaned) >= 4 else ""


def is_path_within(target: Path, allowed_roots: tuple) -> bool:
    try:
        resolved = target.resolve()
    except OSError:
        return False
    for root in allowed_roots:
        try:
            allowed = Path(root).resolve()
            if resolved == allowed or allowed in resolved.parents:
                return True
        except OSError:
            continue
    return False


def check_local_request(headers, port: int) -> tuple:
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}", "127.0.0.1", "localhost"}
    host = (headers.get("Host") or "").strip().lower()
    if host and host not in allowed_hosts:
        return False, "Tu choi ket noi: chi cho phep truy cap noi bo 127.0.0.1."
    for header_name in ("Origin", "Referer"):
        value = (headers.get(header_name) or "").strip().lower()
        if value and not (
            value == f"http://127.0.0.1:{port}"
            or value == f"http://localhost:{port}"
            or value.startswith(f"http://127.0.0.1:{port}/")
            or value.startswith(f"http://localhost:{port}/")
        ):
            return False, f"Tu choi ket noi: {header_name} khong thuoc may cuc bo."
    return True, ""
