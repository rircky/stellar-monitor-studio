# Stellar Monitor Studio v1.0.1

- A aba **Visor** tem três ações independentes. **Enviar só informações** aplica tema e tempos sem regravar o clipe. **Enviar só animação** troca o clipe e preserva a programação. **Enviar informações e animação** aplica os dois. O Studio orienta o cadastro do ESP32 antes de tentar transferir dados.
- O firmware inclui o transporte STZ1 para reduzir o tamanho dos quadros RGB565 sem perda de pixels. A animação continua local no ESP32. O serviço usa STF1 quando conectado a firmware anterior compatível.
- O serviço mede a latência do último quadro ao reservar espaço para a próxima transição e tenta restabelecer a conexão quando o transporte rejeita um quadro.

Validação em um ESP32-C3 físico no CachyOS. Após o backup integral verificado e a atualização de app0, o envio pela interface confirmou o clipe já gravado e aplicou a programação. Em seis ciclos sem reconexão, as informações ficaram entre 15,056 e 15,061 s, e a animação entre 8,197 e 8,203 s. O teste físico reaproveitou o clipe; a escrita de um clipe diferente foi verificada em simulação. O instalador Bazzite foi exercitado em ambiente isolado no CachyOS.

## Instalação e firmware

Baixe o instalador do **CachyOS** ou do **Bazzite x86_64** em **Assets**. Extraia o arquivo e execute `bash instalar.sh` na pasta extraída. O transporte STZ1 exige o firmware incluído nesta release. Em um visor já atualizado, use `bash instalar.sh --sem-firmware` para atualizar apenas o aplicativo.

Antes de atualizar o firmware, cadastre o visor em **Dispositivo → Conexão**. O instalador verifica um backup integral da flash antes de atualizar `app0`. Veja o [guia de instalação](INSTALACAO.md).
