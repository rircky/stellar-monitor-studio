# Guia de instalação

## 1. Identifique seu sistema

Baixe o arquivo apropriado em **Assets** da [release v1.0.1 estável para CachyOS](https://github.com/rircky/stellar-monitor-studio/releases/tag/v1.0.1) ou da [pré-release v1.0.2 para Bazzite](https://github.com/rircky/stellar-monitor-studio/releases/tag/v1.0.2). Extraia o conteúdo antes de iniciar. Você pode conferir o arquivo baixado com o `SHA256SUMS` publicado na release:

```bash
sha256sum --ignore-missing -c SHA256SUMS
```

### CachyOS ou Arch Linux

Use **stellar-monitor-studio-1.0.1-cachyos.tar.gz**. Abra um terminal na pasta extraída e rode `bash instalar.sh`. O assistente chama o pacman para instalar o pacote e as dependências nos repositórios configurados. A senha do administrador só é necessária nessa etapa. Depois, procure **Stellar Monitor Studio** no menu.

### Bazzite x86_64

Use **stellar-monitor-studio-1.0.2-bazzite-x86_64.tar.gz**. Entre no **modo Desktop**, abra um terminal na pasta extraída e rode `bash instalar.sh`. Python, Tkinter, Pillow, PySerial e esptool acompanham o instalador. O aplicativo fica no diretório de dados do seu usuário e aparece no menu do modo Desktop. Faça essa instalação sem sudo. Se necessário, o instalador pede autorização para cadastrar um único ESP32 detectado e ajustar o grupo serial com backup; somente o ajuste de grupo usa sudo. Após a inclusão no grupo, encerre a sessão e entre novamente. O firmware não é atualizado por padrão. A versão anterior e os dados pessoais são preservados. Para restaurar as integrações anteriores, execute `bash instalar.sh --restaurar`. Veja os detalhes em `LEIA-ME.txt` dentro do instalador.

## 2. Cadastre seu visor

1. Conecte somente o visor Stellar que você pretende configurar.
2. Em **Dispositivo → Conexão**, selecione seu ESP32 e clique em **Cadastrar ESP32**.
3. Confira o identificador mostrado e confirme. O cadastro é gravado no seu perfil. Ele permite selecionar o dispositivo correto durante o envio e a atualização.

O cadastro identifica a interface USB. A atualização também confere no dispositivo o chip, a capacidade e a partição antes de gravar. A imagem incluída se destina ao **ESP32-C3 de 4 MiB com visor GC9A01 e pinagem Stellar da BC250**. Outras variantes de HW precisam de avaliação própria.

## 3. Firmware e backup

O firmware incluído na release habilita o transporte compacto. Com firmware V0.7.8, o aplicativo usa o transporte compatível. Para atualizar, execute novamente `bash instalar.sh --com-firmware` na pasta extraída, após o cadastro. Também pode usar `stellar-monitor-studio --atualizar-firmware` no CachyOS. No Bazzite, o instalador imprime o caminho completo do comando avulso.

A atualização lê e verifica **4 MiB** antes de gravar. Apenas `app0` recebe a imagem, preservando os dados da animação. Se a gravação falhar, o script tenta restaurar `app0`. O backup integral e os registros ficam em:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/stellar-monitor-studio/firmware-backups/
```

Use `bash instalar.sh --sem-firmware` para instalar o aplicativo sem a etapa do firmware. Se o USB não aparecer, confira **Dispositivo → Conexão**, permissões do usuário e ocupação da porta. O Bazzite usa o `fuser` do sistema para verificar processos, fornecido por `psmisc`.

## 4. Aplique a programação

Em **Visor → Programação**, escolha um tema, uma animação e os tempos das duas fases. Clique em **Enviar informações e animação**. Para mudar só o tema e os tempos, use **Enviar só informações**. Para trocar apenas o clipe local, use **Enviar só animação**. Depois da confirmação, o Studio pode ser fechado. O serviço de usuário continua ligado enquanto a sessão e o computador estiverem em execução.

Se estiver migrando de uma instalação antiga, você pode passar `--migrar-de "/caminho/da/pasta-antiga"`. Preserve a pasta anterior até o primeiro envio pela versão nova. Para liberar a porta para diagnóstico manual, use **Desativar segundo plano**.
