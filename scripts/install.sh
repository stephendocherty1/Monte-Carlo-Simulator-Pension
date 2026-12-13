#!/usr/bin/env bash
# Set up the planner on a Raspberry Pi: Python environment, background service
# and a desktop launcher. Safe to run again.
set -euo pipefail

cd "$(dirname "$0")/.."
APP_DIR="$(pwd)"

echo "==> Creating Python environment"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip >/dev/null
.venv/bin/pip install -r requirements.txt

mkdir -p data

echo "==> Installing background service (starts at login)"
mkdir -p ~/.config/systemd/user
sed "s#__APP_DIR__#${APP_DIR}#g" scripts/planner.service > ~/.config/systemd/user/montecarlo-planner.service
systemctl --user daemon-reload
systemctl --user enable --now montecarlo-planner.service

echo "==> Adding desktop launcher"
mkdir -p ~/.local/share/applications
cp scripts/planner.desktop ~/.local/share/applications/montecarlo-planner.desktop
if [ -d ~/Desktop ]; then
  cp scripts/planner.desktop ~/Desktop/montecarlo-planner.desktop
  chmod +x ~/Desktop/montecarlo-planner.desktop
fi

echo
echo "Done. Open the 'Monte Carlo Planner' icon, or go to http://localhost:8002"
