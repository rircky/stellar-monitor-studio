#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
command -v arduino-cli >/dev/null || { echo 'arduino-cli não encontrado. Nenhuma instalação automática.' >&2; exit 1; }
arduino-cli version
arduino-cli core list
arduino-cli lib list
out=$(mktemp -d "$PWD/build-XXXXXX")
echo "Saída: $out"
# Map compiler-injected __FILE__ paths so logs in released firmware are portable.
data_dir=$(arduino-cli config get directories.data)
prefix_flags="-ffile-prefix-map=/$HOME=/build/user -ffile-prefix-map=$HOME=/build/user -ffile-prefix-map=$PWD=/build/stellar -ffile-prefix-map=$data_dir=/build/arduino"
arduino-cli compile --clean --fqbn 'esp32:esp32:esp32c3:CDCOnBoot=cdc,FlashSize=4M' \
    --build-property "compiler.c.extra_flags=$prefix_flags" \
    --build-property "compiler.cpp.extra_flags=$prefix_flags" \
    --output-dir "$out" StellarReceiver 2>&1 | tee "$out/compile.log"
(cd "$out"; find . -maxdepth 1 -type f -name '*.bin' -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)
echo 'Compilação somente; nenhum upload solicitado.'
