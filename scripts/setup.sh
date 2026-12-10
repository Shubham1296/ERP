#!/usr/bin/env bash
# One-command setup for macOS and Ubuntu/Debian.
#   1. installs Docker + Docker Compose ONLY if they are missing (never reinstalls)
#   2. makes sure the Docker daemon is running
#   3. builds and starts this project's stack and, if found next to it, the sibling ERP project
#
#   ./scripts/setup.sh                 # install if needed, start everything
#   ./scripts/setup.sh --only-this     # start just this project
#   ./scripts/setup.sh --install-only  # install Docker, don't start any stack
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
ONLY_THIS=0
INSTALL_ONLY=0

c_info=$'\033[1;35m'; c_ok=$'\033[1;32m'; c_warn=$'\033[1;33m'; c_err=$'\033[1;31m'; c_off=$'\033[0m'
log()  { printf '%s==>%s %s\n' "$c_info" "$c_off" "$*"; }
ok()   { printf '%s ok%s %s\n' "$c_ok" "$c_off" "$*"; }
warn() { printf '%swarn%s %s\n' "$c_warn" "$c_off" "$*" >&2; }
die()  { printf '%serror%s %s\n' "$c_err" "$c_off" "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

usage() { sed -n '2,11p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }
for arg in "$@"; do
  case "$arg" in
    --only-this) ONLY_THIS=1 ;;
    --install-only) INSTALL_ONLY=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; die "unknown option: $arg" ;;
  esac
done

OS="$(uname -s)"
SUDO=""
if [ "$(id -u)" -ne 0 ] && have sudo; then SUDO="sudo"; fi
USE_SUDO_DOCKER=0   # set when the current user can't talk to the daemon yet (fresh docker group membership)

docker_works()  { docker info >/dev/null 2>&1; }
compose_works() { docker compose version >/dev/null 2>&1; }

dc() {
  if [ "$USE_SUDO_DOCKER" = 1 ]; then sudo docker compose "$@"; else docker compose "$@"; fi
}

wait_for_docker() {
  local tries="${1:-90}" i
  for ((i = 0; i < tries; i++)); do
    if docker_works; then USE_SUDO_DOCKER=0; return 0; fi
    if [ "$OS" = "Linux" ] && [ -n "$SUDO" ] && $SUDO docker info >/dev/null 2>&1; then USE_SUDO_DOCKER=1; return 0; fi
    sleep 2
  done
  return 1
}

# ---------------------------------------------------------------- Linux (Ubuntu/Debian)
install_docker_linux() {
  have apt-get || die "Only Ubuntu/Debian (apt) is supported automatically. See https://docs.docker.com/engine/install/"
  [ -r /etc/os-release ] || die "Cannot detect the Linux distribution"
  # shellcheck disable=SC1091
  . /etc/os-release
  local dist codename
  case "${ID:-}" in
    ubuntu|debian) dist="$ID"; codename="${VERSION_CODENAME:-}" ;;
    *) case "${ID_LIKE:-}" in
         *ubuntu*) dist=ubuntu; codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}" ;;
         *debian*) dist=debian; codename="${VERSION_CODENAME:-}" ;;
         *) die "Unsupported distribution '${ID:-unknown}' (Ubuntu/Debian only)" ;;
       esac ;;
  esac
  [ -n "$codename" ] || die "Could not determine the distribution codename"
  [ "$(id -u)" -eq 0 ] || [ -n "$SUDO" ] || die "sudo is required to install Docker"

  log "Adding Docker's official apt repository ($dist $codename)"
  $SUDO apt-get update -y
  $SUDO apt-get install -y ca-certificates curl gnupg
  $SUDO install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$dist/gpg" | $SUDO gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
  $SUDO chmod a+r /etc/apt/keyrings/docker.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$dist $codename stable" \
    | $SUDO tee /etc/apt/sources.list.d/docker.list >/dev/null
  $SUDO apt-get update -y

  if have docker; then
    log "Docker Engine is present; adding only the Compose plugin"
    $SUDO apt-get install -y docker-compose-plugin
  else
    log "Installing Docker Engine and the Compose plugin"
    $SUDO apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
}

start_daemon_linux() {
  if have systemctl && [ -d /run/systemd/system ]; then
    $SUDO systemctl enable --now docker || true
  else
    $SUDO service docker start || true
  fi
  if [ "$(id -u)" -ne 0 ]; then
    case " $(id -nG "$USER") " in
      *" docker "*) ;;
      *) log "Adding $USER to the docker group (takes effect at next login; this run uses sudo for docker)"
         $SUDO usermod -aG docker "$USER" || warn "could not add $USER to the docker group" ;;
    esac
  fi
}

# ---------------------------------------------------------------- macOS
install_docker_mac() {
  if have brew; then
    log "Installing Docker Desktop with Homebrew"
    brew install --cask docker-desktop 2>/dev/null || brew install --cask docker
  else
    local arch url tmp
    arch="$(uname -m)"
    case "$arch" in arm64) url="https://desktop.docker.com/mac/main/arm64/Docker.dmg" ;; x86_64) url="https://desktop.docker.com/mac/main/amd64/Docker.dmg" ;; *) die "Unsupported CPU: $arch" ;; esac
    tmp="$(mktemp -d)"
    log "Downloading Docker Desktop ($arch)"
    curl -fL --progress-bar "$url" -o "$tmp/Docker.dmg"
    log "Installing Docker Desktop (needs your password)"
    hdiutil attach -nobrowse -quiet "$tmp/Docker.dmg"
    sudo /Volumes/Docker/Docker.app/Contents/MacOS/install --accept-license
    hdiutil detach /Volumes/Docker -quiet || true
    rm -rf "$tmp"
  fi
}

mac_add_docker_to_path() {
  local p
  for p in /usr/local/bin /opt/homebrew/bin /Applications/Docker.app/Contents/Resources/bin; do
    case ":$PATH:" in *":$p:"*) ;; *) if [ -d "$p" ]; then PATH="$p:$PATH"; fi ;; esac
  done
  export PATH
  return 0
}

start_daemon_mac() {
  log "Starting Docker Desktop (first launch can take a minute; approve any macOS prompts)"
  open -a Docker
}

# ---------------------------------------------------------------- orchestration
ensure_docker() {
  if [ "$OS" = "Darwin" ]; then mac_add_docker_to_path; fi

  if have docker && compose_works; then
    ok "Docker $(docker --version | sed -E 's/Docker version ([^,]+),.*/\1/') and Compose $(docker compose version --short) are already installed - skipping install"
  else
    case "$OS" in
      Darwin) install_docker_mac; mac_add_docker_to_path ;;
      Linux)  install_docker_linux ;;
      *) die "Unsupported OS '$OS'. On Windows use scripts/setup.ps1" ;;
    esac
    have docker || die "Docker installation finished but 'docker' is not on PATH; open a new terminal and re-run"
    ok "Installed $(docker --version)"
  fi

  if [ "$INSTALL_ONLY" = 1 ]; then
    compose_works || die "docker compose is still unavailable"
    ok "Install-only requested - done"
    exit 0
  fi

  if ! docker_works && ! { [ -n "$SUDO" ] && $SUDO docker info >/dev/null 2>&1; }; then
    case "$OS" in Darwin) start_daemon_mac ;; Linux) start_daemon_linux ;; esac
  elif [ "$OS" = "Linux" ]; then
    start_daemon_linux   # idempotent: ensures enabled + docker group
  fi
  log "Waiting for the Docker daemon"
  wait_for_docker 150 || die "Docker daemon did not become ready. Start Docker and re-run this script."
  compose_works || [ "$USE_SUDO_DOCKER" = 1 ] || die "docker compose is unavailable"
  ok "Docker daemon is running"
}

project_dirs() {
  echo "$ROOT"
  if [ "$ONLY_THIS" = 1 ]; then return 0; fi
  local parent name d
  parent="$(dirname "$ROOT")"
  for name in erp erp2; do
    d="$parent/$name"
    if [ -f "$d/docker-compose.yml" ] && [ "$(cd "$d" && pwd -P)" != "$ROOT" ]; then (cd "$d" && pwd -P); fi
  done
  return 0
}

start_stack() {
  local dir="$1" name port url i
  name="$(basename "$dir")"
  log "Building and starting '$name' (first run downloads images; a few minutes)"
  ( cd "$dir" && dc up -d --build )
  port="$(cd "$dir" && dc port frontend 80 2>/dev/null | head -n1 | sed -E 's/.*:([0-9]+)$/\1/')"
  [ -n "$port" ] || { warn "$name: could not determine the frontend port"; return 0; }
  url="http://localhost:$port"
  printf '    waiting for %s ' "$url"
  for ((i = 0; i < 90; i++)); do
    if curl -fsS -o /dev/null "$url/api/health" 2>/dev/null; then printf '\n'; ok "$name is up: $url"; SUMMARY="$SUMMARY
  $name  ->  $url   (API docs: $url/docs)"; return 0; fi
    printf '.'; sleep 2
  done
  printf '\n'; warn "$name did not answer in time; check: (cd $dir && docker compose logs)"
}

SUMMARY=""
ensure_docker
while IFS= read -r dir; do start_stack "$dir"; done < <(project_dirs)

printf '\n%sReady.%s%s\n' "$c_ok" "$c_off" "$SUMMARY"
printf '\n  Demo login (password for all demo accounts: Demo@Pass123!)\n    admin@example.com  |  manager.us.ar@example.com  |  user.eu.pri@example.com\n'
if [ "$USE_SUDO_DOCKER" = 1 ]; then warn "Log out and back in so the docker group applies; until then use 'sudo docker ...'"; fi
exit 0
