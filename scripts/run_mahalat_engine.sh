#!/usr/bin/env bash
# اجرای موتور تحلیلی رصدخانه محلات (NeighborScope) روی پورت ۸۰۱۰.
# نصب یک‌باره: python3 -m venv .venv-mahalat && .venv-mahalat/bin/pip install -r services/mahalat-engine/requirements-api.txt
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/services/mahalat-engine"
PY="$ROOT/.venv-mahalat/bin/python"
PORT="${MAHALAT_ENGINE_PORT:-8010}"

if [ ! -x "$PY" ]; then
  echo "محیط پایتون پیدا نشد؛ اول این را اجرا کنید:"
  echo "  python3 -m venv .venv-mahalat && .venv-mahalat/bin/pip install -r services/mahalat-engine/requirements-api.txt"
  exit 1
fi

mkdir -p "$ENGINE/data/outputs" "$ENGINE/data/raw" "$ENGINE/data/uploads"
cd "$ENGINE"
exec env PYTHONPATH=src NSCOPE_ROOT=. NSCOPE_OUT=data/outputs NSCOPE_CACHE=data/raw NSCOPE_UPLOADS=data/uploads \
  "$PY" -m uvicorn neighborscope.publish.api:app --host 127.0.0.1 --port "$PORT" --log-level info
