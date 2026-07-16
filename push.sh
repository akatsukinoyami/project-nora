#!/usr/bin/env bash
set -euo pipefail

ssh amiya.local 'set -euo pipefail
cd /DATA/AppData/project-nora
git pull
docker compose up -d --build --force-recreate'
