#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$root"
python="${PYTHON:-.venv/bin/python}"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1

case "${1:-check}" in
  check)
    sha256sum -c results/protocol_sha256.txt
    "$python" -m unittest discover -s tests -q
    ;;
  yancheng)
    pgn="${2:?TWIC 1600 PGN yolunu belirtin.}"
    engine="${3:-/usr/bin/stockfish}"
    demo="$(mktemp -d)"
    for order in ABC CBA; do
      "$python" research.py "$pgn" --event 'CHN YanChen GM Classical' --min-elo 2500 \
        --title GM --encoding latin-1 --stockfish "$engine" --max-exchanges-per-game 2 \
        --seed 42 --quality-depth 12 --position-order "$order" --output "$demo/$order.csv"
    done
    "$python" tests/verify_yancheng_csv.py yancheng_exchanges.csv "$demo/ABC.csv" "$demo/CBA.csv"
    printf 'YanChen çıktıları: %s\n' "$demo"
    ;;
  validation)
    destination="${2:-work/reproduction}"
    engine="${3:-/usr/bin/stockfish}"
    workers="${4:-4}"
    mkdir -p "$destination"
    destination="$(cd -- "$destination" && pwd)"
    project="$destination/project"
    twic="$destination/twic"
    workspace="$destination/validation"
    mkdir -p "$project/results/validation"
    for file in pilot_100.csv pilot_100_bilateral.csv actual_moves.csv post_exchange_performance.csv; do
      cp "results/$file" "$project/results/$file"
    done
    cp results/validation/validation_protocol.md "$project/results/validation/"
    "$python" pilot.py download --twic "$twic" --results "$project/results" --workspace "$workspace"
    "$python" validation_data.py --project "$project" --twic "$twic" --work "$workspace"
    for action in gate full; do
      "$python" validation_engine.py "$action" --project "$project" --work "$workspace" \
        --stockfish "$engine" --workers "$workers"
    done
    "$python" validation_analysis.py --project "$project" --work "$workspace"
    printf 'Geniş doğrulama çıktıları: %s\n' "$project/results/validation"
    ;;
  *)
    printf 'Kullanım: %s [check|yancheng PGN [STOCKFISH]|validation [DİZİN] [STOCKFISH] [İŞÇİ]]\n' "$0" >&2
    exit 2
    ;;
esac
