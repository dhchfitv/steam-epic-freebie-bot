# Steam/Epic Freebie Bot

一個 Windows 本機自動化工具，用來每天檢查 Steam 與 Epic Games 是否有新的限時免費遊戲或 DLC，並透過 Discord 發送中文圖文通知。

> This repository is a sanitized public version. It does not include any Discord webhook, user ID, browser profile, login session, logs, or claimed history.

## Demo

### Discord 圖文通知

![Discord embed demo](docs/assets/discord-embed-demo.png)

### 沒有新品時的簡短通知

![No new items demo](docs/assets/discord-no-new-demo.png)

### 系統架構

![Architecture overview](docs/assets/architecture-overview.png)

## Features

- 每天定時檢查 Steam/Epic 免費遊戲。
- Discord Webhook 中文通知。
- 有新項目時可 @ 使用者並發送圖片卡片。
- 沒有新品時只發簡短摘要，不 @ 使用者。
- 使用 `claimed.json` 避免重複通知。
- Steam 可透過瀏覽器自動化嘗試處理。
- Epic 遇到 CAPTCHA/人機驗證時不繞過，改為通知網址讓使用者手動領取。
- 支援 Windows Task Scheduler 每天自動執行。

## Tech Stack

- Python 3.11+
- Playwright
- Discord Webhook
- JSON state file
- PowerShell scripts
- Windows Task Scheduler

## Project Structure

```text
.
├─ src/freebie_bot/
│  ├─ __main__.py      # CLI entrypoint
│  ├─ steam.py         # Steam detection / claim logic
│  ├─ epic.py          # Epic free-games detection
│  ├─ notify.py        # Discord / local notification
│  ├─ state.py         # claimed.json state
│  ├─ browser.py       # Playwright persistent browser context
│  └─ config.py        # config loader
├─ scripts/
│  ├─ setup.ps1
│  ├─ install_task.ps1
│  ├─ run_once.ps1
│  ├─ set_discord_webhook.ps1
│  └─ create_desktop_shortcut.ps1
├─ docs/assets/
├─ config.example.json
├─ requirements.txt
└─ pyproject.toml
```

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .\config.example.json .\config.json
```

Edit `config.json`:

```json
{
  "discord_webhook_url": "YOUR_DISCORD_WEBHOOK_URL",
  "discord_mention": "<@YOUR_DISCORD_USER_ID>",
  "dry_run": true
}
```

Do not commit `config.json`.

## First Login

```powershell
.\.venv\Scripts\python.exe -m freebie_bot login --platform steam
```

The browser profile is stored locally in `data/browser-profile`. It is intentionally ignored by Git.

## Run

Dry-run:

```powershell
.\.venv\Scripts\python.exe -m freebie_bot run --dry-run
```

Real run:

```powershell
.\.venv\Scripts\python.exe -m freebie_bot run --claim
```

Install daily Windows scheduled task:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_task.ps1
```

## Safety Notes

This tool does not bypass CAPTCHA, 2FA, human verification, payment confirmation, or platform security checks. If a platform requires manual verification, the bot reports the game URL and asks the user to claim it manually.

## Why I Built This

This project started from a daily-life problem: limited-time free games are easy to miss. I turned that repeated manual workflow into a small maintainable automation system with scheduling, state tracking, Discord notifications, and explicit safety boundaries.

