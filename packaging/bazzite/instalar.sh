#!/usr/bin/env bash
set -euo pipefail

bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
firmware=ask
migration=()
while (( $# )); do
    case "$1" in
        --com-firmware) firmware=yes; shift ;;
        --sem-firmware) firmware=no; shift ;;
        --migrar-de)
            [[ $# -ge 2 ]] || { echo 'Informe a pasta depois de --migrar-de.' >&2; exit 2; }
            migration=(--migrar-de "$(realpath -e -- "$2")"); shift 2 ;;
        --help|-h)
            echo 'Uso: bash instalar.sh [--com-firmware|--sem-firmware] [--migrar-de /pasta/antiga]'
            exit 0 ;;
        *) echo "Opção desconhecida: $1" >&2; exit 2 ;;
    esac
done
[[ $EUID -ne 0 ]] || { echo 'Execute sem sudo, com seu usuário normal.' >&2; exit 1; }
[[ $(uname -m) == x86_64 ]] || { echo 'Esta edição portátil é para x86_64.' >&2; exit 1; }
(cd -- "$bundle" && sha256sum --quiet --strict -c SHA256SUMS)

runtime="$bundle/payload/python/bin/python3"
data=$("$runtime" -c 'import sys; sys.path.insert(0,sys.argv[1]); from app_paths import user_data; print(user_data().parent)' "$bundle/payload/app")
target="$data/stellar-monitor-studio/bazzite/1.0.1"
mkdir -p -- "$(dirname -- "$target")"
if [[ -e "$target" ]]; then
    if [[ ! -f "$target/.sha256" ]] || ! cmp -s "$target/.sha256" "$bundle/SHA256SUMS"; then
        echo "Já existe outra instalação em $target. Preserve-a em outro nome antes de reinstalar." >&2
        exit 1
    fi
else
    temporary=$(mktemp -d "$(dirname -- "$target")/.instalacao-XXXXXX")
    trap 'rm -rf -- "$temporary"' EXIT
    cp -a -- "$bundle/payload/." "$temporary/"
    cp -- "$bundle/SHA256SUMS" "$temporary/.sha256"
    mv -T --no-clobber -- "$temporary" "$target"
    [[ ! -d "$temporary" ]] || { echo 'Outra instalação foi concluída simultaneamente.' >&2; exit 1; }
    trap - EXIT
fi
launcher="$target/stellar-monitor-studio"
"$launcher" --preparar "${migration[@]}"

# Exec uses Desktop Entry quoting, not shell quoting. Escape quotes and percent field codes.
"$target/python/bin/python3" - "$data" "$target" <<'PY'
from pathlib import Path
import re
import shutil
import sys

data, target = map(Path, sys.argv[1:])
applications = data / 'applications'
applications.mkdir(parents=True, exist_ok=True)
launcher = str(target / 'stellar-monitor-studio')
if any(c in launcher for c in '\r\n'):
    sys.exit('A pasta de instalação contém quebras de linha.')
command = '"' + re.sub(r'([\\`"$])', r'\\\1', launcher).replace('%', '%%').replace('\\', '\\\\') + '"'
for size in (32, 64, 128, 256):
    icon = data / f'icons/hicolor/{size}x{size}/apps/stellar-monitor-studio-bazzite.png'
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(target / f'app/assets/stellar-{size}.png', icon)
desktop = applications / 'stellar-monitor-studio-bazzite.desktop'
desktop.write_text(
    '[Desktop Entry]\nType=Application\nName=Stellar Monitor Studio\n'
    'Comment=Crie temas e programe o visor circular do ESP32\n'
    f'Exec={command}\nIcon=stellar-monitor-studio-bazzite\nTerminal=false\n'
    'Categories=Utility;\nActions=Manual;\n\n'
    f'[Desktop Action Manual]\nName=Manual do usuário\nExec={command} --manual\n',
    encoding='utf-8',
)
PY

if [[ "$firmware" != no ]]; then
    if device=$("$launcher" --detectar-esp32 2>/dev/null); then
        if [[ "$firmware" == ask ]]; then
            printf 'ESP32 identificado: %s\n' "$device"
            printf 'Fazer backup da flash e atualizar o firmware agora? [s/N] '
            read -r answer || answer=''
            case "$answer" in [sS]|[sS][iI][mM]) firmware=yes ;; esac
        fi
        if [[ "$firmware" == yes ]] && ! "$launcher" --atualizar-firmware; then
            echo 'O aplicativo está instalado. Consulte o erro da atualização do firmware acima.' >&2
            exit 1
        fi
    else
        echo 'ESP32 cadastrado indisponível. Cadastre-o em Dispositivo → Conexão. A atualização pode ser feita depois.'
    fi
fi
printf '\nAbra Stellar Monitor Studio no menu de aplicativos.\n'
printf 'Atualização avulsa: %q --atualizar-firmware\n' "$launcher"
