#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python3 - "$tmp" <<'PY'
from pathlib import Path
import sys
from PIL import Image, ImageDraw
from frame_protocol import encode

root = Path(sys.argv[1])
image = Image.new('RGB', (240, 240), '#141925')
ImageDraw.Draw(image).ellipse((36, 12, 190, 210), fill='#8250ff')
(root / 'raw').write_bytes(encode(image, 17))
(root / 'compact').write_bytes(encode(image, 17, compact=True))
PY
g++ -std=c++17 -Wall -Wextra -pedantic firmware/host_receiver_test.cpp -o "$tmp/receiver"
g++ -std=c++17 -Wall -Wextra -pedantic firmware/host_compact_test.cpp -o "$tmp/compact-test"
"$tmp/receiver" "$tmp/raw"
"$tmp/compact-test" "$tmp/raw" "$tmp/compact"
echo 'Quadros STF1 e STZ1 verificados pixel a pixel; CRC e repetição inválida recusados.'
