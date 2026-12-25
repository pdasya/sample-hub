#!/usr/bin/env sh
# Prepares a cloud session of Claude Code for `pnpm check`: Node.js, dependencies, PostgreSQL.
# Safe to run again. Run it again when a session resumes: Docker does not survive a restart.
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

# The image of cloud sessions has Node.js 24 next to its default, older version. Links instead of a
# changed PATH, because each command of Claude starts with the original PATH.
PATH="$HOME/.local/bin:$PATH"
export PATH
node_major=$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)
if [ "$node_major" -lt 24 ]; then
  if [ ! -x /opt/node24/bin/node ]; then
    echo "Node.js 24.18 or newer is needed, and /opt/node24 does not exist: is this a cloud session?" >&2
    exit 1
  fi
  mkdir -p "$HOME/.local/bin"
  for tool in node npm npx; do
    ln -sfn "/opt/node24/bin/$tool" "$HOME/.local/bin/$tool"
  done
fi

if ! docker info >/dev/null 2>&1; then
  docker_log=${TMPDIR:-/tmp}/dockerd.log
  setsid nohup dockerd >"$docker_log" 2>&1 </dev/null &
  tries=0
  until docker info >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -ge 30 ]; then
      echo "Docker did not start, see $docker_log" >&2
      exit 1
    fi
    sleep 1
  done
fi

# In parallel, because each one mostly waits for the network.
docker compose up --quiet-pull --wait --wait-timeout 120 db &
database=$!
pnpm install --frozen-lockfile &
packages=$!
uv sync --locked
wait "$packages"
wait "$database"

sh scripts/setup-claude.sh
echo "Ready: node $(node --version), pnpm $(pnpm --version), PostgreSQL on localhost:5432"
