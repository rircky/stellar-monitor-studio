#!/usr/bin/env bash
# Ajuste mínimo, somente após autorização explícita do usuário pelo instalador.
set -euo pipefail
[[ $EUID == 0 && $# == 4 ]] || { echo 'Use o instalador para autorizar o ajuste.' >&2; exit 2; }
user=$1; port=$2; group=$3; gid=$4
[[ $user =~ ^[a-zA-Z_][a-zA-Z0-9_.-]*$ && $user != root && $gid =~ ^[0-9]+$ && $port =~ ^/dev/tty(ACM|USB)[0-9]+$ ]] || exit 2
[[ $group == dialout || $group == uucp ]] || { echo 'Grupo não reconhecido como grupo serial; recusado.' >&2; exit 2; }
[[ -c $port && $(stat -c %g -- "$port") == "$gid" ]] || { echo 'Porta ou grupo mudou; ajuste cancelado.' >&2; exit 2; }
node=$(realpath -e -- "/sys/class/tty/${port##*/}/device")
usb=no
while [[ $node == /sys/* ]]; do
    if [[ -r $node/idVendor && -r $node/idProduct ]]; then
        [[ $(<"$node/idVendor") == 303a && $(<"$node/idProduct") == 1001 ]] && usb=yes
        break
    fi
    node=${node%/*}
done
[[ $usb == yes ]] || { echo 'O dispositivo não corresponde ao USB Espressif esperado.' >&2; exit 2; }
[[ $(getent group "$group" | cut -d: -f3) == "$gid" ]] || { echo 'Grupo/GID inconsistente.' >&2; exit 2; }
uid=$(id -u "$user"); (( uid >= 1000 )) || exit 2
before=$(id -G "$user")
if [[ " $before " == *" $gid "* ]]; then
    echo 'Usuário já pertence ao grupo. Encerre a sessão ou reinicie para renovar as permissões.'
    exit 0
fi
count=$(awk -F: -v g="$group" '$1==g {n++} END {print n+0}' /etc/group)
(( count <= 1 )) || { echo 'Entradas duplicadas em /etc/group; não alterado.' >&2; exit 2; }
if (( count == 0 )); then
    [[ -r /usr/lib/group ]] || exit 2
    entry=$(awk -F: -v g="$group" '$1==g {print}' /usr/lib/group)
    [[ $(awk -F: -v g="$group" '$1==g {n++} END {print n+0}' /usr/lib/group) == 1 ]] || exit 2
    [[ $(cut -d: -f3 <<<"$entry") == "$gid" ]] || exit 2
else
    [[ $(awk -F: -v g="$group" '$1==g {print $3}' /etc/group) == "$gid" ]] || exit 2
fi
backup=$(mktemp -d /root/stellar-usb-backup-XXXXXXXX)
chmod 700 "$backup"
cp -a -- /etc/group /etc/gshadow "$backup/"
cmp -s "$backup/group" /etc/group; cmp -s "$backup/gshadow" /etc/gshadow
printf 'Backup de permissões: %s\n' "$backup"
committed=no
rollback() {
    local rc=$?
    if [[ $committed != yes ]]; then
        echo 'Falha no ajuste de grupos; restaurando os arquivos originais.' >&2
        cp -a -- "$backup/group" /etc/group && cp -a -- "$backup/gshadow" /etc/gshadow || echo "RESTAURE MANUALMENTE a partir de $backup" >&2
    fi
    exit "$rc"
}
trap rollback EXIT
# Em Fedora Atomic, os grupos de sistema podem estar somente em /usr/lib/group.
if (( count == 0 )); then
    echo "$entry" >> /etc/group
fi
usermod -aG "$group" "$user"
[[ $(awk -F: -v g="$group" '$1==g {n++} END {print n+0}' /etc/group) == 1 ]]
after=$(id -G "$user")
[[ " $after " == *" $gid "* ]]
for old in $before; do [[ " $after " == *" $old "* ]]; done
# Os outros grupos administrativos devem permanecer byte-a-byte equivalentes por linha.
diff -q <(awk -F: -v g="$group" '$1!=g' "$backup/group" | sort) <(awk -F: -v g="$group" '$1!=g' /etc/group | sort) >/dev/null
committed=yes
printf 'Permissão concedida ao grupo %s. Reinicie ou saia e entre novamente; não há reinicialização automática.\n' "$group"
