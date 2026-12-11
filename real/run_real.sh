#!/usr/bin/env bash
# CloudShell: download VW press images (media.vw.com), render cards, send via RCS.
# Usage: bash run_real.sh +15551234567 [wheels|models|compare|all]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HOME/real"; mkdir -p "$WORK/downloads" "$WORK/cards"
B=https://media.vw.com/assets/images/medium
for n in \
 20064-27-atlas-sel-premium-sacramentogreen-driverfront1.png \
 19676-26-tiguan-selr-lineturbo-avocadogreenmetallicdeepblackpearl-driverfront-jelly.png \
 19675-26-taos-seblack-4motion-brightmossgreenmetallicdeepblackpearl-driverfront-jelly.png \
 19679-26-id-4-awdprosplus-mountainlakebluemetallicwithblackroof-driverfront-jelly.png \
 19672-26-jetta-sel-montereybluepearl-driverfront-jelly.png \
 20262-my27-atlas-sacramento-green-cotu-alf2641-1.jpg \
 20254-my27-atlas-sacramento-green-cotu-alf2814-1.jpg ; do
  [ -s "$WORK/downloads/$n" ] || curl -sf -A "Mozilla/5.0 (internal demo)" -o "$WORK/downloads/$n" "$B/$n"
done
python3 -c "import PIL" 2>/dev/null || pip3 install -q --user pillow
python3 -I "$HERE/build_cards.py" "$WORK/downloads" "$WORK/cards"
python3 -I "$HERE/send_real.py" "$WORK/cards" "$1" "${2:-all}"
