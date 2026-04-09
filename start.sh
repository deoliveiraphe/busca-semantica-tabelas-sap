#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# start.sh — Inicia o SAP Table Semantic Search completo
#
# Uso:
#   ./start.sh          → inicia backend (Docker) + frontend (Vite)
#   ./start.sh --build  → força rebuild da imagem Docker antes de subir
#   ./start.sh --stop   → para todos os serviços
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

# ── Cores ─────────────────────────────────────────────────────────────────────
BOLD='\033[1m'
DIM='\033[2m'
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
RESET='\033[0m'

# ── Configurações ─────────────────────────────────────────────────────────────
COMPOSE_FILE="docker-compose.yml"
FRONTEND_DIR="frontend"
API_URL="http://localhost:8000/health"
FRONTEND_URL="http://localhost:5173"
API_TIMEOUT=120   # segundos para aguardar a API ficar pronta
FRONTEND_LOG="/tmp/sap_frontend.log"
FRONTEND_PID_FILE="/tmp/sap_frontend.pid"

# ── Helpers ───────────────────────────────────────────────────────────────────
log()     { echo -e "${BOLD}${BLUE}[SAP]${RESET}  $*"; }
ok()      { echo -e "${BOLD}${GREEN}[OK]${RESET}   $*"; }
warn()    { echo -e "${BOLD}${YELLOW}[WARN]${RESET} $*"; }
error()   { echo -e "${BOLD}${RED}[ERR]${RESET}  $*" >&2; }
section() { echo -e "\n${BOLD}${CYAN}▶ $*${RESET}"; }

# ── Banner ─────────────────────────────────────────────────────────────────────
print_banner() {
  echo -e "${BOLD}${BLUE}"
  echo "  ╔═══════════════════════════════════════╗"
  echo "  ║    SAP Table Semantic Search 🔍       ║"
  echo "  ╚═══════════════════════════════════════╝"
  echo -e "${RESET}"
}

# ── Verificação de dependências ────────────────────────────────────────────────
check_deps() {
  section "Verificando dependências"

  local missing=0

  for cmd in docker node npm curl; do
    if command -v "$cmd" &>/dev/null; then
      ok "$cmd encontrado ($(command -v "$cmd"))"
    else
      error "$cmd não encontrado — instale antes de continuar."
      missing=1
    fi
  done

  # Docker daemon rodando?
  if ! docker info &>/dev/null 2>&1; then
    error "Docker daemon não está rodando. Inicie o Docker e tente novamente."
    missing=1
  fi

  # docker compose v2?
  if ! docker compose version &>/dev/null 2>&1; then
    error "Docker Compose v2 não encontrado. Atualize o Docker Desktop ou instale o plugin."
    missing=1
  fi

  if [[ $missing -eq 1 ]]; then
    echo ""
    error "Dependências faltando. Abortando."
    exit 1
  fi
}

# ── Parar tudo ─────────────────────────────────────────────────────────────────
stop_all() {
  section "Parando todos os serviços"

  # Frontend
  if [[ -f "$FRONTEND_PID_FILE" ]]; then
    local pid
    pid=$(cat "$FRONTEND_PID_FILE")
    # kill the process group (Vite spawns children)
    if kill -0 "$pid" 2>/dev/null; then
      kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
      ok "Frontend parado (PID $pid)"
    fi
    rm -f "$FRONTEND_PID_FILE"
  fi

  # Backend
  if [[ -f "$COMPOSE_FILE" ]]; then
    log "Parando containers Docker…"
    docker compose down --remove-orphans
    ok "Containers parados"
  fi
}

# ── Aguardar API ───────────────────────────────────────────────────────────────
wait_for_api() {
  local elapsed=0
  local interval=3

  log "Aguardando API em ${API_URL}…"
  while [[ $elapsed -lt $API_TIMEOUT ]]; do
    if curl -sf "$API_URL" -o /dev/null 2>/dev/null; then
      return 0
    fi
    sleep "$interval"
    elapsed=$((elapsed + interval))
    printf "${DIM}.${RESET}"
  done

  echo ""
  return 1
}

# ── Instalar deps do frontend ──────────────────────────────────────────────────
ensure_frontend_deps() {
  if [[ ! -d "${FRONTEND_DIR}/node_modules" ]]; then
    log "Instalando dependências do frontend…"
    npm install --prefix "$FRONTEND_DIR" --silent
    ok "node_modules instalados"
  fi
}

# ── Limpeza ao sair (Ctrl+C) ───────────────────────────────────────────────────
cleanup() {
  echo ""
  warn "Interrompido pelo usuário. Encerrando serviços…"
  stop_all
  echo -e "\n${BOLD}Até logo! 👋${RESET}\n"
  exit 0
}

trap cleanup SIGINT SIGTERM

# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════
print_banner

# ── Modo --stop ───────────────────────────────────────────────────────────────
if [[ "${1:-}" == "--stop" ]]; then
  stop_all
  exit 0
fi

# ── Flag --build ──────────────────────────────────────────────────────────────
BUILD_FLAG=""
if [[ "${1:-}" == "--build" ]]; then
  BUILD_FLAG="--build"
fi

check_deps

# ── 1. Backend (Docker Compose) ───────────────────────────────────────────────
section "Iniciando backend (ChromaDB + FastAPI)"
log "Comandos: docker compose up -d $BUILD_FLAG"

# shellcheck disable=SC2086
docker compose up -d $BUILD_FLAG

ok "Containers iniciados"

# ── 2. Aguardar API estar pronta ──────────────────────────────────────────────
section "Aguardando API FastAPI"

if wait_for_api; then
  echo ""
  ok "API pronta em ${API_URL}"
else
  echo ""
  error "API não respondeu em ${API_TIMEOUT}s. Veja os logs com: docker compose logs app"
  error "Dica: na primeira build o modelo (~80MB) é baixado — pode demorar mais."
  exit 1
fi

# ── Mostrar doc_count do /health ──────────────────────────────────────────────
DOC_COUNT=$(curl -sf "$API_URL" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('document_count',0))" 2>/dev/null || echo "?")
log "Documentos indexados: ${BOLD}${DOC_COUNT}${RESET}"

if [[ "$DOC_COUNT" == "0" || "$DOC_COUNT" == "?" ]]; then
  echo ""
  warn "Base de dados vazia. Para indexar tabelas SAP, execute:"
  echo -e "  ${DIM}curl -X POST http://localhost:8000/ingest \\${RESET}"
  echo -e "  ${DIM}  -H 'Content-Type: application/json' \\${RESET}"
  echo -e "  ${DIM}  -d '{\"tables\": [\"QMEL\", \"MARA\", \"VBAK\", \"EKKO\", \"KNA1\"]}'${RESET}"
fi

# ── 3. Frontend (Vite dev server) ─────────────────────────────────────────────
section "Iniciando frontend (Vite)"

ensure_frontend_deps

# Inicia Vite em background, capturando PID do grupo de processos
setsid npm run dev --prefix "$FRONTEND_DIR" > "$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!
echo $FRONTEND_PID > "$FRONTEND_PID_FILE"

# Aguarda Vite imprimir a URL (até 20s)
local_timeout=20
elapsed=0
while [[ $elapsed -lt $local_timeout ]]; do
  if grep -q "Local:" "$FRONTEND_LOG" 2>/dev/null; then
    break
  fi
  sleep 1
  elapsed=$((elapsed + 1))
done

if grep -q "Local:" "$FRONTEND_LOG" 2>/dev/null; then
  ok "Frontend pronto em ${FRONTEND_URL}"
else
  warn "Frontend pode ainda estar iniciando. Logs em: ${FRONTEND_LOG}"
fi

# ── Resumo ─────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}═══════════════════════════════════════════${RESET}"
echo -e "${BOLD}  Tudo rodando! Acesse:${RESET}"
echo ""
echo -e "  🌐  Frontend    →  ${BOLD}${CYAN}${FRONTEND_URL}${RESET}"
echo -e "  ⚡  API         →  ${BOLD}${CYAN}http://localhost:8000${RESET}"
echo -e "  📖  Swagger UI  →  ${BOLD}${CYAN}http://localhost:8000/docs${RESET}"
echo -e "  🗄️  ChromaDB    →  ${BOLD}${CYAN}http://localhost:8001${RESET}"
echo ""
echo -e "${DIM}  Pressione Ctrl+C para parar tudo.${RESET}"
echo -e "${BOLD}${GREEN}═══════════════════════════════════════════${RESET}"
echo ""

# ── Tail dos logs do backend ────────────────────────────────────────────────
log "Logs do backend (Ctrl+C para sair):"
echo ""
docker compose logs -f app
