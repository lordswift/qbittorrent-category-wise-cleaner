
#!/usr/bin/env python3

QBT Category Cleaner
--------------------
- Connects to qBittorrent WebUI
- Re-categorizes torrents based on simple rules (name substring / tag)
- Optionally removes empty categories not in a whitelist
- Can create missing categories referenced in rules
- Safe DRY_RUN mode by default

Configuration is via environment variables (can be provided by a .env file).
See `.env.example`.

This script uses `qbittorrent-api` high-level client. Relevant methods include:
- `torrents_info` to list torrents
- `torrents_categories` to fetch category definitions
- `torrents_set_category` to change a torrent's category
- `torrents_create_category` to add categories (if enabled)
- `torrents_remove_categories` to delete categories (if enabled)

Docs: https://qbittorrent-api.readthedocs.io/en/latest/apidoc/torrents.html

MIT License; no warranty.

import os
import json
import logging
import sys
import re
from typing import Dict, List, Any

from dotenv import load_dotenv
import qbittorrentapi

# ---------- Logging ----------
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("qbt_cleaner")

# ---------- Env / Config ----------
load_dotenv(override=False)

def getenv_bool(key: str, default: bool) -> bool:
    v = os.environ.get(key, str(default)).strip().lower()
    return v in ("1", "true", "yes", "on")

QBT_HOST = os.environ.get("QBT_HOST", "localhost").strip()
QBT_PORT = int(os.environ.get("QBT_PORT", "8080"))
QBT_SCHEME = os.environ.get("QBT_SCHEME", "http").strip()
QBT_USERNAME = os.environ.get("QBT_USERNAME", "admin")
QBT_PASSWORD = os.environ.get("QBT_PASSWORD", "")
QBT_VERIFY_CERT = getenv_bool("QBT_VERIFY_CERT", True)

DRY_RUN = getenv_bool("DRY_RUN", True)
CREATE_MISSING_CATEGORIES = getenv_bool("CREATE_MISSING_CATEGORIES", False)
DELETE_EMPTY_CATEGORIES = getenv_bool("DELETE_EMPTY_CATEGORIES", False)
WHITELIST_CATEGORIES = set([s.strip() for s in os.environ.get("WHITELIST_CATEGORIES", "").split(",") if s.strip()])

# Rules: category -> list of matchers
#   matcher: {"name_contains": "foo"} or {"has_tag": "bar"}
RULES_JSON = os.environ.get("RULES_JSON", "{}")
try:
    CATEGORY_RULES: Dict[str, List[Dict[str, Any]]] = json.loads(RULES_JSON) if RULES_JSON else {}
except json.JSONDecodeError as e:
    log.error("Failed to parse RULES_JSON: %s", e)
    CATEGORY_RULES = {}

def connect_client() -> qbittorrentapi.Client:
    host = f"{QBT_HOST}:{QBT_PORT}" if not re.match(r"^https?://", QBT_HOST, flags=re.I) else QBT_HOST
    base = host if re.match(r"^https?://", host, flags=re.I) else f"{QBT_SCHEME}://{host}"
    log.info("Connecting to qBittorrent WebUI at %s", base)
    client = qbittorrentapi.Client(host=base, username=QBT_USERNAME, password=QBT_PASSWORD, VERIFY_WEBUI_CERTIFICATE=QBT_VERIFY_CERT)
    try:
        client.auth_log_in()
    except qbittorrentapi.LoginFailed as e:
        log.error("Login failed: %s", e)
        sys.exit(2)
    return client

def ensure_categories(client: qbittorrentapi.Client, categories_needed: List[str]) -> None:
    if not CREATE_MISSING_CATEGORIES:
        return
    existing = set((client.torrents_categories() or {}).keys())
    to_create = [c for c in categories_needed if c not in existing]
    for cat in to_create:
        if DRY_RUN:
            log.info("[DRY_RUN] Would create category: %s", cat)
        else:
            log.info("Creating category: %s", cat)
            client.torrents_create_category(name=cat)

def match_rules(t_name: str, t_tags: List[str]) -> str | None:
    t_name_lower = t_name.lower()
    tags_lower = {t.lower() for t in t_tags}
    for category, rules in CATEGORY_RULES.items():
        for r in rules:
            name_contains = (r.get("name_contains") or "").lower().strip()
            has_tag = (r.get("has_tag") or "").lower().strip()
            ok_name = (not name_contains) or (name_contains in t_name_lower)
            ok_tag  = (not has_tag) or (has_tag in tags_lower)
            if ok_name and ok_tag:
                return category
    return None

def recategorize(client: qbittorrentapi.Client) -> None:
    torrents = client.torrents_info()
    if torrents is None:
        log.info("No torrents found.")
        return

    # Gather categories referenced in rules for optional auto-create
    referenced_categories = list(CATEGORY_RULES.keys())
    ensure_categories(client, referenced_categories)

    changes = 0

    for t in torrents:
        name = getattr(t, "name", "<unknown>")
        thash = getattr(t, "hash", None) or getattr(t, "torrent_hash", None)
        current_cat = getattr(t, "category", "") or ""
        # tags may be a comma string or list depending on version; normalize
        raw_tags = getattr(t, "tags", "") or ""
        if isinstance(raw_tags, str):
            tags = [s for s in (s.strip() for s in raw_tags.split(",")) if s]
        else:
            tags = list(raw_tags)

        desired = match_rules(name, tags)

        if desired and desired != current_cat:
            if DRY_RUN:
                log.info("[DRY_RUN] Would set category: %r -> %r (torrent: %s)", current_cat, desired, name)
            else:
                log.info("Setting category: %r -> %r (torrent: %s)", current_cat, desired, name)
                client.torrents_set_category(category=desired, torrent_hashes=thash)
                changes += 1

    log.info("Recategorize complete. Changes: %d", changes)

def remove_empty_categories(client: qbittorrentapi.Client) -> None:
    if not DELETE_EMPTY_CATEGORIES:
        return
    # List torrents per category
    categories = list((client.torrents_categories() or {}).keys())
    if not categories:
        return

    to_delete: List[str] = []
    for cat in categories:
        if cat in WHITELIST_CATEGORIES:
            continue
        # If no torrents in a category, consider deleting
        torrents_in_cat = client.torrents_info(category=cat) or []
        if len(torrents_in_cat) == 0:
            to_delete.append(cat)

    if not to_delete:
        log.info("No empty categories to delete.")
        return

    if DRY_RUN:
        log.info("[DRY_RUN] Would delete categories: %s", ", ".join(sorted(to_delete)))
    else:
        log.info("Deleting categories: %s", ", ".join(sorted(to_delete)))
        client.torrents_remove_categories(categories=to_delete)

def main() -> int:
    client = connect_client()
    try:
        recategorize(client)
        remove_empty_categories(client)
    finally:
        # logout not strictly necessary; session times out
        try:
            client.auth_log_out()
        except Exception:
            pass
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
