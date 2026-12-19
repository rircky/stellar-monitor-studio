#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
case "${1:-ambas}" in
    cachyos|ambas) platform=${1:-ambas} ;;
    *) echo 'Uso: bash packaging/build-release.sh [cachyos|ambas]' >&2; exit 2 ;;
esac
dist="$root/dist"
cache="$root/build/downloads"
mkdir -p "$dist" "$cache"
stage=$(mktemp -d /tmp/stellar-release-XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/source"
tar --exclude=.git --exclude=./dist --exclude=./build --exclude=./pkg --exclude=./src \
    --exclude='__pycache__' --exclude='build-*' --exclude='*.bak' --exclude=programacao.json \
    --exclude=animacao-local.json --exclude=aparencia.json --exclude=dispositivo.json \
    -cf - . | tar --warning=no-timestamp -xf - -C "$stage/source"
(
    cd "$stage/source"
    PACKAGER="Rircky <rircky@users.noreply.github.com>" BUILDDIR="$stage/build" PKGDEST="$stage" makepkg --nodeps --cleanbuild --noconfirm
)
version=$(sed -n 's/^pkgver=//p' "$root/PKGBUILD")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
package="$stage/stellar-monitor-studio-$version-1-any.pkg.tar.zst"
cachyos="stellar-monitor-studio-$version-cachyos"
mkdir "$stage/$cachyos"
cp "$package" packaging/cachyos/{instalar.sh,LEIA-ME.txt} "$stage/$cachyos/"
(cd "$stage/$cachyos" && sha256sum ./*.pkg.tar.zst > SHA256SUMS)
tar -czf "$dist/$cachyos.tar.gz" -C "$stage" "$cachyos"

if [[ "$platform" == ambas ]]; then
    bazzite="stellar-monitor-studio-$version-bazzite-x86_64"
    bundle="$stage/$bazzite"
    payload="$bundle/payload"
    mkdir -p "$payload" "$stage/arch"
    bsdtar -xf "$package" -C "$stage/arch"
    cp -a "$stage/arch/usr/lib/stellar-monitor-studio" "$payload/app"
    cp -a "$stage/arch/usr/share/doc/stellar-monitor-studio/manual.pdf" "$payload/"
    cp -a "$stage/arch/usr/share/licenses/stellar-monitor-studio" "$payload/licencas"
    for font in DejaVuSans.ttf DejaVuSans-Bold.ttf DejaVuSansMono.ttf; do
        path=$(fc-match --format '%{file}' "DejaVu Sans:style=Book")
        path="$(dirname -- "$path")/$font"
        install -m644 "$path" "$payload/app/defaults/fontes/$font"
    done
    cp packaging/bazzite/{runtime-requirements.txt,origem-python.txt} "$payload/licencas/"
    cp packaging/bazzite/{stellar-monitor-studio,fontconfig-stellar.conf} "$payload/"
    install -m755 packaging/bazzite/bazzite_usb_permissions.sh "$payload/app/"
    cp packaging/bazzite/{instalar.sh,instalador.py,LEIA-ME.txt,TESTES.txt} "$bundle/"

    runtime="$cache/cpython-3.13.18-20261208-x86_64.tar.gz"
    url=https://github.com/astral-sh/python-build-standalone/releases/download/20261208/cpython-3.13.18%2B20261208-x86_64-unknown-linux-gnu-install_only.tar.gz
    if [[ ! -f "$runtime" ]]; then
        curl -fLsS --retry 2 "$url" -o "$stage/runtime.tar.gz"
        mv -- "$stage/runtime.tar.gz" "$runtime"
    fi
    printf '%s  %s\n' 6e24eee2abe08fd5947b9ca12511eafdfc4bf26a78567e085c2e08cfd039d685 "$runtime" |
        sha256sum --strict -c -
    tar -xzf "$runtime" -C "$payload"
    python="$payload/python/bin/python3"
    "$python" -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple \
        -r packaging/bazzite/runtime-requirements.txt
    "$python" -m pip check
    # The launcher invokes modules through the bundled interpreter. Generated
    # console scripts with the build directory in their shebang are not needed.
    while IFS= read -r -d '' executable; do
        case "$(head -c 120 "$executable")" in
            '#!'*stellar-release-*) rm -- "$executable" ;;
        esac
    done < <(find "$payload/python/bin" -maxdepth 1 -type f ! -name 'python*' -print0)
    find "$payload" -type d -name __pycache__ -prune -exec rm -rf -- {} +
    (cd "$bundle" && find . -type f ! -path ./SHA256SUMS -printf "%P\0" | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
    tar -czf "$dist/$bazzite.tar.gz" -C "$stage" "$bazzite"
fi
(
    cd "$dist"
    files=("$cachyos.tar.gz")
    if [[ "$platform" == ambas ]]; then files+=("$bazzite.tar.gz"); fi
    sha256sum "${files[@]}" > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
