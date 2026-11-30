#!/usr/bin/env bash
# One-time server setup for the regime bot (Ubuntu 24.04). Run as root:
#   bash setup.sh
# It installs Python, puts the bot in /opt/regime-bot, asks for your Telegram details
# (typed only on the server, never in chat), and turns on the timers. PAPER TRADING ONLY.
set -euo pipefail

REPO_DIR=/opt/regime-bot
if [ ! -d "$REPO_DIR/.git" ]; then
  echo "First copy the code to $REPO_DIR (see README, step 'Put the code on the server')."; exit 1
fi

apt-get update -y && apt-get install -y python3 python3-venv tzdata
id regimebot >/dev/null 2>&1 || useradd --system --home "$REPO_DIR" --shell /usr/sbin/nologin regimebot
python3 -m venv "$REPO_DIR/.venv"
"$REPO_DIR/.venv/bin/pip" install -q -e "$REPO_DIR"
mkdir -p "$REPO_DIR/state"
chown -R regimebot:regimebot "$REPO_DIR"

if [ ! -f /etc/regimebot.env ]; then
  read -r -p "Telegram bot token (from @BotFather): " -s TOKEN; echo
  read -r -p "Your Telegram chat id: " CHAT
  umask 077
  printf 'TELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\n' "$TOKEN" "$CHAT" > /etc/regimebot.env
  chown root:regimebot /etc/regimebot.env && chmod 640 /etc/regimebot.env
fi

cp "$REPO_DIR"/deploy/systemd/* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now regimebot-listen.service
systemctl enable --now regimebot-run.timer regimebot-nightly.timer regimebot-report.timer
echo "Done. Check with: systemctl list-timers 'regimebot*'"
