# Stellar Monitor Studio v1.0.1

- **Enviar informações e animação** é o único envio de programação. O Studio orienta o cadastro do ESP32 antes de tentar transferir dados e verifica a disponibilidade do visor antes de pausar o serviço anterior.
- O firmware inclui o transporte STZ1 para reduzir o tamanho dos quadros RGB565 sem perda de pixels. A animação continua local no ESP32. O serviço usa STF1 quando conectado a firmware anterior compatível.
- O serviço mede a latência do último quadro ao reservar espaço para a próxima transição e tenta reconectar após correções de erros de quadro.

Validação em um ESP32-C3 físico no CachyOS. Após o backup integral verificado e a atualização de app0, o envio pela interface confirmou o clipe já gravado e aplicou a programação. Em seis ciclos sem reconexão, as informações ficaram entre 15,056 e 15,061 s, e a animação entre 8,197 e 8,203 s. O teste físico reaproveitou o clipe; a escrita de um clipe diferente foi verificada em simulação. O instalador Bazzite foi exercitado em ambiente isolado no CachyOS.
