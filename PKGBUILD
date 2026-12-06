pkgname=stellar-monitor-studio
pkgver=1.0.1
pkgrel=1
pkgdesc='Editor de temas e programação do visor circular do Stellar Monitor Studio'
arch=('any')
license=('MIT')
depends=('python' 'tk' 'python-pillow' 'python-pyserial' 'esptool>=5.7' 'psmisc'
         'ttf-dejavu' 'hicolor-icon-theme' 'systemd' 'xdg-utils')
options=('!strip' '!debug')

package() {
    local project="$startdir"
    local app="$pkgdir/usr/lib/$pkgname"
    local file
    local modules=(
        animation_pack animation_upload app_paths backups color_dialog conditional devices effects font_library
        frame_protocol frame_sender gauge hardware_config installed_setup recovery sensors simulation stf_usb studio
        studio_appearance studio_device_page studio_library_page studio_toolbar theme theme_library visor_dialog
        visor_migration visor_player visor_service
    )
    for file in "${modules[@]}"; do
        install -Dm644 "$project/$file.py" "$app/$file.py"
    done
    install -Dm755 "$project/packaging/cachyos/stellar-monitor-studio" "$pkgdir/usr/bin/$pkgname"
    install -Dm755 "$project/packaging/common/atualizar-firmware.sh" "$app/atualizar-firmware.sh"
    install -Dm644 "$project/packaging/cachyos/stellar-monitor-studio.desktop" "$pkgdir/usr/share/applications/$pkgname.desktop"
    for file in 32 64 128 256; do
        install -Dm644 "$project/assets/stellar-$file.png" "$app/assets/stellar-$file.png"
        install -Dm644 "$project/assets/stellar-$file.png" "$pkgdir/usr/share/icons/hicolor/${file}x${file}/apps/$pkgname.png"
    done
    for file in manifest.json originais.zip; do
        install -Dm644 "$project/assets/themes/$file" "$app/assets/themes/$file"
    done
    for file in "$project"/assets/themes/{themes/*.json,previews/*.png,rgb565/*.png}; do
        install -Dm644 "$file" "$app/assets/themes/${file#"$project/assets/themes/"}"
    done
    for file in "$project"/animes/*.{gif,webp}; do
        [[ -f "$file" ]] || continue
        install -Dm644 "$file" "$app/defaults/animes/${file##*/}"
    done
    install -Dm644 "$project/animes/LEIA-ME.txt" "$app/defaults/animes/LEIA-ME.txt"
    for file in "$project"/fontes/*.ttf; do
        install -Dm644 "$file" "$app/defaults/fontes/${file##*/}"
    done
    for file in "$project"/fontes/licencas/*; do
        install -Dm644 "$file" "$pkgdir/usr/share/licenses/$pkgname/fonts/${file##*/}"
    done
    for file in "$project"/tema_exemplo_*.json; do
        install -Dm644 "$file" "$app/defaults/temas/${file##*/}"
    done
    for file in StellarReceiver.ino.bin SHA256SUMS; do
        install -Dm644 "$project/firmware-bin/$file" "$app/firmware-bin/$file"
    done
    install -Dm644 "$project/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    install -Dm644 "$project/docs/Manual-Stellar-Monitor-Studio-v1.0.1.pdf" "$pkgdir/usr/share/doc/$pkgname/manual.pdf"
}
