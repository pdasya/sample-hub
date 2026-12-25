#!/usr/bin/env sh
# Prepares a cloud session of Claude Code for `pnpm check`: Node.js, dependencies, PostgreSQL.
# Safe to run again. Run it again when a session resumes: Docker does not survive a restart.
set -eu

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  echo "This script changes the machine, so it runs only in a cloud session of Claude Code. See README.md for the setup on a computer." >&2
  exit 1
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

# The image of cloud sessions has Node.js 24 next to its default, older version. Links instead of a
# changed PATH, because each command of Claude starts with the original PATH.
PATH="$HOME/.local/bin:$PATH"
export PATH
node_is_new_enough() {
  node -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major > 24 || (major === 24 && minor >= 18) ? 0 : 1)' 2>/dev/null
}
if ! node_is_new_enough; then
  if [ ! -x /opt/node24/bin/node ]; then
    echo "Node.js 24.18 or newer is needed, and /opt/node24 does not exist" >&2
    exit 1
  fi
  mkdir -p "$HOME/.local/bin"
  for tool in node npm npx; do
    ln -sfn "/opt/node24/bin/$tool" "$HOME/.local/bin/$tool"
  done
  # The shell remembers where it found the old one.
  hash -r
  if ! node_is_new_enough; then
    echo "Node.js 24.18 or newer is needed, found $(node --version)" >&2
    exit 1
  fi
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
# Wait for all three even after an error, so that none keeps running behind a second attempt.
failed=0
uv sync --locked || failed=1
wait "$packages" || failed=1
wait "$database" || failed=1
if [ "$failed" -ne 0 ]; then
  echo "The setup failed, see the errors above" >&2
  exit 1
fi

sh scripts/setup-claude.sh
echo "Ready: node $(node --version), pnpm $(pnpm --version), PostgreSQL on localhost:5432"
