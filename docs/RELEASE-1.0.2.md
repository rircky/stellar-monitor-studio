# Stellar Monitor Studio v1.0.2 — Bazzite x86_64

Pré-release voltada à correção da instalação portátil no Bazzite. Para CachyOS / Arch, a versão estável publicada permanece a v1.0.1.

## Melhorias

- Runtime Python 3.13.18 de 20261208, com Tcl/Tk 9.0.5 e suporte Xft: restaura fontes escaláveis, ícones e aparência do editor.
- Fontes incluídas no pacote usadas pelo renderizador mesmo quando não estão instaladas no sistema; preserva os tamanhos e estilos dos textos e métricas.
- Instalação offline no perfil do usuário; não requer sobreposição de RPMs ou mudanças na ESP.
- Reaproveita cadastro, temas, animações, fontes e programação existentes; valida a integridade e faz backup antes de mudar as integrações.
- Cadastro opcional do único ESP32 elegível; solicita sudo apenas quando necessário e autorizado para o grupo serial real, com backup de `/etc/group` e `/etc/gshadow` e verificação contra duplicidade.
- Mantém a versão anterior, migra o serviço existente quando as condições são atendidas e permite restaurar atalhos e serviço.
- Firmware e biblioteca de 20 temas e 20 animações preservados. Não grava firmware por padrão.

## Instalação

Baixe `stellar-monitor-studio-1.0.2-bazzite-x86_64.tar.gz` e `SHA256SUMS` em Assets na pasta de downloads, confira a integridade com `sha256sum -c SHA256SUMS`, extraia o pacote e no modo Desktop execute, sem sudo:

```bash
bash instalar.sh
```

Abra o Studio no menu de aplicativos. Quando necessária a inclusão no grupo serial, saia da sessão e entre novamente. Para restaurar as integrações, use `bash instalar.sh --restaurar`. O manual PDF é o da V1.0.1; as instruções atualizadas do instalador estão no LEIA-ME.

## Validação

O usuário confirmou a RC1 visual e funcional em Bazzite Deck/BC250. O pacote final passou em testes offline de instalação isolada, reinstalação, restauração, renderização dos 20 temas e leitura das 20 animações. A migração/ajuste serial foram simulados. A instalação definitiva em hardware, incluindo o serviço ativo e a eventual adição privilegiada ao grupo, ainda deve ser confirmada no Bazzite. Veja o relatório TESTES.txt incluído no pacote.
