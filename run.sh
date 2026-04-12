#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -x "${ROOT_DIR}/env/bin/python" ]]; then
	PYTHON="${ROOT_DIR}/env/bin/python"
else
	PYTHON="python3"
fi

WIDTH="${WIDTH:-1920}"
HEIGHT="${HEIGHT:-1200}"
FPS="${FPS:-30}"
HEADLESS="${HEADLESS:-1}"
MAX_FRAMES="${MAX_FRAMES:-0}"

"${PYTHON}" "${ROOT_DIR}/main.py" --bootstrap-only >/dev/null

SIM_ARGS=(
	"${ROOT_DIR}/simulation.py"
	--stream-stdout
	--width "${WIDTH}"
	--height "${HEIGHT}"
	--fps "${FPS}"
)

if [[ "${HEADLESS}" == "1" ]]; then
	SIM_ARGS+=(--headless)
fi

if [[ "${MAX_FRAMES}" != "0" ]]; then
	SIM_ARGS+=(--max-frames "${MAX_FRAMES}")
fi

"${PYTHON}" -u "${SIM_ARGS[@]}" "$@" | \
	"${PYTHON}" -u "${ROOT_DIR}/main.py" --raw-stdin --width "${WIDTH}" --height "${HEIGHT}" --fps "${FPS}"
