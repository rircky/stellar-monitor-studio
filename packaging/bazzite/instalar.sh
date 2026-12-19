#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ${1-} == --help || ${1-} == -h ]]; then
    cat <<'EOF'
Stellar Monitor Studio 1.0.2 para Bazzite x86_64
Uso: bash instalar.sh [--sem-firmware|--com-firmware] [--migrar-de PASTA]
       [--permissoes|--sem-permissoes] [--cadastrar-unico|--sem-cadastro]
       [--sem-migrar-servico]
     bash instalar.sh --restaurar [--backup PASTA]
Por padrão não atualiza firmware. Pergunta apenas se for necessário cadastrar
um novo visor ou conceder permissões seriais. Não reinicia o sistema.
EOF
    exit 0
fi
[[ $EUID -ne 0 ]] || { echo 'Execute sem sudo, com seu usuário normal.' >&2; exit 1; }
[[ $(uname -m) == x86_64 ]] || { echo 'Esta edição portátil é para x86_64.' >&2; exit 1; }
(cd -- "$bundle" && sha256sum --quiet --strict -c SHA256SUMS)
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
unset PYTHONHOME PYTHONPATH TCL_LIBRARY TK_LIBRARY
exec "$bundle/payload/python/bin/python3" -B "$bundle/instalador.py" "$@"
