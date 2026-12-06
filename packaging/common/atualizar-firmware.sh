#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PYTHONDONTWRITEBYTECODE=1

case "${1-}" in
    --help|-h)
        echo 'Uso: bash instalar-firmware.sh [--check]'
        echo 'Sem argumentos: faz backup integral e atualiza somente a partição app0.'
        echo '--check: valida o binário e o esptool sem acessar o ESP32 ou o systemd.'
        exit 0 ;;
    --check|'') ;;
    *) echo "Opção desconhecida: $1" >&2; exit 2 ;;
esac
[[ $# -le 1 ]] || { echo 'Use --help para consultar as opções.' >&2; exit 2; }

fail() { printf '%s\n' "$*" >&2; exit 1; }

unit=stellar-visor.service
legacy=stellar-monitor.service
unit_file="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/$unit"
binary=firmware-bin/StellarReceiver.ino.bin
app_address=0x10000
app_length=0x140000
flash_length=0x400000

(cd firmware-bin && sha256sum --strict -c SHA256SUMS)
[[ $(stat -c %s "$binary") -le $((app_length)) ]] || fail 'O firmware excede o tamanho de app0.'
esptool_python=$(python3 -c 'from devices import esptool_python; print(esptool_python() or "")')
[[ -n "$esptool_python" ]] || fail 'esptool indisponível. Use a instalação local do projeto ou ~/.venv-esptool.'
"$esptool_python" -m esptool --chip esp32c3 image-info "$binary" > /dev/null
if [[ ${1-} == --check ]]; then
    echo 'Verificações offline concluídas.'
    exit 0
fi

[[ $EUID -ne 0 ]] || fail 'Execute com seu usuário normal.'
exec 9>"${XDG_RUNTIME_DIR:-$HOME}/stellar-firmware-install.lock"
flock -n 9 || fail 'Já existe uma instalação em andamento.'
[[ $(systemctl --user show "$legacy" -p ActiveState --value) == inactive ]] ||
    fail 'O serviço original stellar-monitor.service precisa estar inativo.'
fragment=$(systemctl --user show "$unit" -p FragmentPath --value)
[[ -z "$fragment" || "$fragment" == "$unit_file" ]] ||
    fail "O serviço do visor está em outro caminho: $fragment"
if [[ -e "$unit_file" ]]; then
    [[ ! -L "$unit_file" && $(head -n 1 "$unit_file") == '# Gerado pelo Stellar Monitor Studio' ]] ||
        fail 'O serviço instalado não foi reconhecido como pertencente ao Studio.'
fi

port=$(python3 -c 'from devices import expected_device; print(expected_device().alias)')
expected_mac=$(python3 -c 'import sys; from hardware_config import mac_for_alias; print(mac_for_alias(sys.argv[1]))' "$port")
esp=("$esptool_python" -m esptool --chip esp32c3 --port "$port")
backup_dir="${XDG_STATE_HOME:-$HOME/.local/state}/stellar-monitor-studio/firmware-backups"
mkdir -p -- "$backup_dir"
backup=$(mktemp -d "$backup_dir/esp32-c3-$(date +%Y%m%d-%H%M%S)-XXXXXX")
printf 'Backup e registros em %s\n' "$backup"
previous_state=$(systemctl --user show "$unit" -p ActiveState --value)
bootloader=0
written=0
service_paused=0

legacy_inactive() {
    [[ $(systemctl --user show "$legacy" -p ActiveState --value) == inactive ]]
}

check_port() {
    python3 -c 'from devices import check_port, expected_device; check_port(expected_device().port)'
}

recover() {
    local result=$?
    trap - EXIT
    trap '' INT TERM HUP
    if (( result == 0 )); then
        exit 0
    fi
    set +e
    echo 'Instalação interrompida. Restaurando o estado anterior quando possível.' >&2
    if (( written )); then
        if ! sha256sum --strict -c "$backup/SHA256SUMS" || ! legacy_inactive || ! check_port ||
           ! "${esp[@]}" --baud 460800 --after no-reset write-flash "$app_address" "$backup/app0.bin" ||
           ! "${esp[@]}" --before no-reset --after hard-reset verify-flash "$app_address" "$backup/app0.bin"; then
            echo "Restauração inconclusiva. O visor continua pausado. Backup em $backup." >&2
            exit 2
        fi
        echo 'Aplicação anterior restaurada e verificada.'
    elif (( bootloader )); then
        if ! legacy_inactive || ! check_port || ! "${esp[@]}" --before no-reset run; then
            echo 'O ESP32 pode ter ficado em modo de gravação. Reinicie-o antes de reativar o serviço.' >&2
            exit 2
        fi
    fi
    if (( service_paused )); then
        systemctl --user start "$unit" || exit 2
    fi
    exit "$result"
}

trap recover EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

if [[ -n "$fragment" || "$previous_state" == active ]]; then
    systemctl --user stop "$unit"
    if [[ "$previous_state" == active ]]; then service_paused=1; fi
fi
legacy_inactive || fail 'O serviço original ficou ativo. Gravação cancelada.'
check_port
bootloader=1
"${esp[@]}" --no-stub --after no-reset get-security-info | tee "$backup/security-info.txt"
grep -Eiq 'Secure Boot:[[:space:]]*Disabled' "$backup/security-info.txt" ||
    fail 'Secure Boot ativo ou não identificado. Gravação cancelada.'
grep -Eiq 'Flash Encryption:[[:space:]]*Disabled' "$backup/security-info.txt" ||
    fail 'Criptografia da flash ativa ou não identificada. Gravação cancelada.'
"${esp[@]}" --before no-reset --after no-reset flash-id | tee "$backup/dispositivo.log"
grep -Eiq "MAC:[[:space:]]*$expected_mac([[:space:]]|$)" "$backup/dispositivo.log" ||
    fail 'O MAC do chip não corresponde ao ESP32 esperado.'
grep -Eiq 'Detected flash size:[[:space:]]*4[[:space:]]*MB' "$backup/dispositivo.log" ||
    fail 'O chip precisa ter 4 MiB de flash.'

"${esp[@]}" --before no-reset --after no-reset read-flash 0x8000 0x1000 "$backup/particoes.bin"
python3 - "$backup/particoes.bin" "$app_address" "$app_length" <<'PYTABLE'
import struct
import sys
from pathlib import Path

table = Path(sys.argv[1]).read_bytes()
app_address, app_length = (int(value, 0) for value in sys.argv[2:])
entries = []
for magic, kind, subtype, address, size, label, _flags in struct.iter_unpack('<HBBII16sI', table):
    if magic != 0x50AA:
        break
    entries.append((kind, subtype, address, size, label.rstrip(b'\0')))
expected = (0, 0x10, app_address, app_length, b'app0')
if expected not in entries or any(
    row != expected and row[2] < app_address + app_length and row[2] + row[3] > app_address
    for row in entries
):
    sys.exit('A tabela do ESP32 não confirma app0 na área esperada. Gravação cancelada.')
PYTABLE

"${esp[@]}" --before no-reset --after no-reset --baud 460800 \
    read-flash 0x0 "$flash_length" "$backup/flash-original.bin"
[[ $(stat -c %s "$backup/flash-original.bin") -eq $((flash_length)) ]] ||
    fail 'O backup integral não contém os 4 MiB esperados.'
"${esp[@]}" --before no-reset --after no-reset --baud 460800 \
    verify-flash 0x0 "$backup/flash-original.bin"
dd if="$backup/flash-original.bin" of="$backup/app0.bin" bs=4096 \
    skip=$((app_address / 4096)) count=$((app_length / 4096)) status=none
[[ $(stat -c %s "$backup/app0.bin") -eq $((app_length)) ]] || fail 'Cópia de app0 incompleta.'
sha256sum "$backup/flash-original.bin" "$backup/app0.bin" > "$backup/SHA256SUMS"
sha256sum --strict -c "$backup/SHA256SUMS"

if cmp -s -n "$(stat -c %s "$binary")" "$binary" "$backup/app0.bin"; then
    echo 'Firmware V0.7.8 já presente. Verificando sem regravar.'
else
    legacy_inactive || fail 'O serviço original ficou ativo. Gravação cancelada.'
    check_port
    written=1
    "${esp[@]}" --before no-reset --after no-reset --baud 460800 write-flash "$app_address" "$binary"
fi
"${esp[@]}" --before no-reset --after hard-reset verify-flash "$app_address" "$binary"
bootloader=0
# Uma falha na reconexão do serviço não invalida o firmware já verificado.
trap - EXIT

# Espere a interface voltar após a reinicialização, conferindo sua identidade.
for (( attempt=0; attempt<24; ++attempt )); do
    if check_port > /dev/null 2>&1; then break; fi
    sleep 0.5
done
check_port
if (( service_paused )); then
    systemctl --user start "$unit"
fi
printf 'Firmware verificado. Backup integral em %s/flash-original.bin\n' "$backup"
