#!/usr/bin/env bash
set -euo pipefail

# the server pulls from the remote, so local commits must be there first
git push

ssh amiya 'set -euo pipefail
cd /DATA/AppData/project-nora
git pull
docker compose up -d --build --force-recreate'
