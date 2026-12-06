#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
package=stellar-monitor-studio-1.0.0-1-any.pkg.tar.zst
firmware=ask
migration=()
while (( $# )); do
    case "$1" in
        --com-firmware) firmware=yes; shift ;;
        --sem-firmware) firmware=no; shift ;;
        --migrar-de)
            [[ $# -ge 2 ]] || { echo 'Informe a pasta depois de --migrar-de.' >&2; exit 2; }
            migration=(--migrar-de "$(realpath -- "$2")"); shift 2 ;;
        --help|-h)
            echo 'Uso: bash instalar.sh [--com-firmware|--sem-firmware] [--migrar-de /pasta/antiga]'
            exit 0 ;;
        *) echo "Opção desconhecida: $1" >&2; exit 2 ;;
    esac
done
[[ $EUID -ne 0 ]] || { echo 'Execute com seu usuário normal. O script chama sudo apenas para o pacman.' >&2; exit 1; }
command -v pacman >/dev/null || { echo 'Este instalador é para CachyOS/Arch Linux.' >&2; exit 1; }
(cd -- "$bundle" && sha256sum --strict -c SHA256SUMS)
sudo pacman -U -- "$bundle/$package"
/usr/bin/stellar-monitor-studio --preparar "${migration[@]}"

if [[ "$firmware" != no ]]; then
    if device=$(/usr/bin/stellar-monitor-studio --detectar-esp32 2>/dev/null); then
        if [[ "$firmware" == ask ]]; then
            printf 'ESP32 identificado: %s\n' "$device"
            printf 'Fazer backup da flash e atualizar o firmware agora? [s/N] '
            read -r answer || answer=''
            [[ "$answer" != [sS] && "$answer" != [sS][iI][mM] ]] || firmware=yes
        fi
        if [[ "$firmware" == yes ]]; then
            if ! /usr/bin/stellar-monitor-studio --atualizar-firmware; then
                echo 'O aplicativo está instalado. A etapa do firmware terminou com erro; confira a mensagem acima.' >&2
                exit 1
            fi
        fi
    else
        echo 'ESP32 cadastrado indisponível. Cadastre-o em Dispositivo → Conexão. O firmware pode ser atualizado depois pelo comando abaixo.'
    fi
fi

printf '\nAbra Stellar Monitor Studio no menu de aplicativos.\n'
printf 'Para atualizar o firmware depois: stellar-monitor-studio --atualizar-firmware\n'
