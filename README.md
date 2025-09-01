
# qbt-cleaner (TrueNAS SCALE‑friendly)

A minimal, **TrueNAS SCALE–friendly** Python utility to tidy up **qBittorrent** categories (and optionally tags) using the official [`qbittorrent-api`](https://pypi.org/project/qbittorrent-api/) client.  
It is designed to be executed from a **cron task** with an isolated **Python virtual environment** (no `apt`, no system `pip` required).

---

## Why this exists (the problem & the fix)

**Problem**: Radarr, Sonarr, and other downloader apps use qBittorrent in TrueNAS SCALE but **don't automatically delete torrents and their downloaded files** after importing the content. This leads to:
- Accumulation of completed torrents in qBittorrent
- Wasted disk space from duplicate files
- Cluttered torrent interface
- Manual cleanup becoming tedious

**Solution**: This script provides automated cleanup by:
1. **Leveraging the "completed" tag** that downloader apps add to torrents after successful import
2. **Scheduled cleanup** via cron job to periodically remove completed torrents and their files
3. **TrueNAS SCALE-friendly setup** with isolated virtual environment (no system-wide package installation required)
4. **Configurable rules** for different categories and cleanup behaviors

**Technical approach**: 
- Create a project‑local **virtual environment** (here named `qbt-env`)
- Install Python dependencies into that venv
- Run the script via the venv's Python from cron
- Use qBittorrent's WebUI API to manage torrents and categories

---

## What the cleaner does

- Connects to qBittorrent WebUI using `qbittorrent-api`
- **Identifies completed torrents** by looking for the "completed" tag added by Radarr, Sonarr, etc.
- **Removes completed torrents and their files** to free up disk space
- **Optionally creates** missing categories referenced in your rules
- **Re-categorizes** torrents according to simple, declarative rules (match by name substring or tag)
- **Optionally removes** empty categories not in a whitelist
- Supports **DRY_RUN** mode so you can preview actions safely

> The behavior is intentionally conservative by default. Enable/adjust features via environment variables in `.env`.

---

## Repo layout

```
qbt-cleaner/
├─ src/
│  └─ qbt_cleaner/
│     └─ qbt_category_cleaner.py   # the script
├─ .env.example                     # copy to .env and edit
├─ requirements.txt                 # python dependencies
├─ run_cleaner.sh                   # activate venv and run the script
├─ setup_venv.sh                    # create venv (qbt-env) and install deps
├─ crontab_example.txt              # examples for cron / TrueNAS SCALE GUI
└─ README.md
```

---

## Prerequisites

- qBittorrent WebUI enabled and reachable from where this script runs.
- A user with WebUI credentials that can read/manage torrents.
- **Python 3.9+** available on the box where cron runs (TrueNAS SCALE ships a working `python3`).

---

## Quick start

```bash
# 1) Clone/download this repo onto your NAS or a system that can reach qBittorrent
cd /mnt/main/Shared/Backups/NAS/scripts   # or any directory you prefer
git clone https://github.com/<your-username>/qbt-cleaner.git
cd qbt-cleaner

# 2) Create the virtualenv and install deps (venv name is *qbt-env*)
bash setup_venv.sh

# 3) Configure
cp .env.example .env
# edit .env and fill in QBT_HOST/PORT/USER/PASS and your rules/flags

# 4) Test in DRY_RUN first (no changes will be made)
./run_cleaner.sh

# 5) If it looks good, set DRY_RUN=false in your .env and run again
./run_cleaner.sh
```

---

## Cron on TrueNAS SCALE

**Option A – GUI** (recommended):
1. *Tasks → Cron Jobs → Add*  
2. **User**: pick a user that can access your dataset (often `root` or a service user).  
3. **Command**:  
   ```
   /bin/bash -lc '/mnt/main/Shared/Backups/NAS/scripts/qbt-cleaner/run_cleaner.sh >> /mnt/main/Shared/Backups/NAS/scripts/qbt-cleaner/logs/cron.log 2>&1'
   ```
4. **Schedule**: as you like (e.g., daily).  
5. Save.

**Option B – crontab**: see `crontab_example.txt` for a classic cron entry.

> The `-lc` ensures the login shell sources environment files and the venv activation behaves as expected.

---

## Configuration

Copy `.env.example` to `.env` and fill in:

- **Connection**
  - `QBT_HOST` – Hostname or IP of qBittorrent (no scheme), e.g. `localhost`
  - `QBT_PORT` – WebUI port, e.g. `8080`
  - `QBT_SCHEME` – `http` or `https` (default `http`)
  - `QBT_USERNAME` / `QBT_PASSWORD`
  - `QBT_VERIFY_CERT` – `true|false` verify TLS certs when using https (default `true`)

- **Behavior toggles**
  - `DRY_RUN` – `true|false` (default `true`) – log intended actions without changing anything
  - `CREATE_MISSING_CATEGORIES` – `true|false` (default `false`)
  - `DELETE_EMPTY_CATEGORIES` – `true|false` (default `false`)
  - `WHITELIST_CATEGORIES` – comma‑separated list of categories that should **never** be auto‑deleted

- **Rules**
  - `RULES_JSON` – JSON object mapping **category → list of match rules**.  
    A rule can match by substring in torrent **name** or by **tag**.
    Example is in `.env.example`.

---

## Usage notes

- The script uses the high‑level client documented here:  
  - `torrents_categories`, `torrents_set_category`, `torrents_remove_categories`, `torrents_info`, etc.  
    (See the [qbittorrent-api docs](https://qbittorrent-api.readthedocs.io/en/latest/apidoc/torrents.html) for signatures and details.)
- If your WebUI requires HTTPS with a self‑signed cert, set `QBT_SCHEME=https` and `QBT_VERIFY_CERT=false` (accepts the risk).

---

## Troubleshooting

- **`ModuleNotFoundError: qbittorrentapi`** — you likely ran the script with the *system* Python. Use `./run_cleaner.sh` so it runs inside `qbt-env`.
- **Permission/Path errors** — make sure the cron job's user can read your repo folder and has execute permissions on the `.sh` files (`chmod +x *.sh`).
- **Login fails** — verify host/port/user/pass and that the WebUI is reachable from the NAS.

---

## License

MIT — do whatever, just no warranty.
