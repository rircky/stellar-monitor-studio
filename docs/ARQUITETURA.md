# Arquitetura e manutenção

| Componente | Responsabilidade |
| --- | --- |
| `studio.py`, `studio_*.py`, `visor_dialog.py` | Editor Tkinter, Biblioteca, Programação e diagnóstico. |
| `theme.py`, `theme_library.py`, `font_library.py` | Renderização, manifesto de fábrica, prévias, fontes e arquivos do usuário. |
| `sensors.py`, `simulation.py` | Aquisição no Linux e dados simulados para edição. |
| `visor_player.py`, `visor_service.py`, `visor_migration.py` | Temporização, serviço systemd por usuário e migração de programação. |
| `frame_protocol.py`, `stf_usb.py` e `firmware/StellarReceiver/` | Transferência STF1, fluxo USB, confirmações e reprodução local. |
| `animation_pack.py`, `animation_upload.py` | Conversão offline e gravação da animação com confirmação. |
| `devices.py`, `hardware_config.py` | Inventário USB e seleção explícita do visor cadastrado. |

O Studio envia quadros RGB565 na fase de informações. Na fase animada, ele solicita ao firmware que reproduza o clipe armazenado em flash. O cronômetro conta a partir da confirmação da fase. A animação pode ser acionada pelo firmware depois que o computador para de fornecer dados.

Temas de fábrica, arquivos pessoais, programação e cadastro USB têm papéis distintos. A conexão guarda o identificador em `$XDG_CONFIG_HOME/stellar-monitor-studio/dispositivo.json` ou em `~/.config` quando a variável não está definida. A identidade não faz parte da distribuição. Os arquivos graváveis do aplicativo instalado ficam na pasta XDG do usuário.

## Firmware

Alvo `esp32:esp32:esp32c3:CDCOnBoot=cdc,FlashSize=4M`. A compilação de referência usa Arduino CLI 1.6.0, core ESP32 3.3.5 e GFX Library for Arduino 1.6.4. O comando `bash firmware/compile-only.sh` compila localmente em uma pasta temporária do projeto. Os instaladores usam uma imagem verificada de `app0` e nunca precisam aplicar uma imagem integral.

## Empacotamento

Em CachyOS/Arch, instale as ferramentas de construção do sistema e execute `bash packaging/build-release.sh cachyos`. Para gerar também o pacote portátil, execute `bash packaging/build-release.sh ambas`. O segundo passo usa a distribuição portátil da Astral (20261208, Tcl/Tk 9.0.5 com Xft para fontes escaláveis) com SHA-256 fixado e as versões de bibliotecas em `packaging/bazzite/runtime-requirements.txt`. Use a rede somente para obter essas dependências na primeira construção.

Os arquivos são gravados em `dist/`. O estágio Bazzite reaproveita a lista de arquivos do PKGBUILD, aplicando os ajustes do runtime portátil. O instalador Bazzite 1.0.2 está em `packaging/bazzite/instalador.py`, com um helper de permissão USB separado e backups antes de alterar integrações; a atualização de firmware requer autorização explícita. O manual em Markdown é editável. O PDF é gerado com `python3 packaging/render-manual.py . docs/Manual-Stellar-Monitor-Studio-v1.0.0.pdf`, com ReportLab e as fontes indicadas pelo script.
