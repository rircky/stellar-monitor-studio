# Como contribuir

Abra uma **Issue** com a versão, o sistema, um resumo do comportamento e passos para reproduzir. Para problemas no visor, diga se a falha ocorre na prévia, no USB ou no serviço. Remova dos relatórios o identificador USB, o MAC, os caminhos pessoais e qualquer credencial. Evite enviar dumps da flash.

Para testar localmente, instale Python 3 com Tkinter, Pillow, PySerial, DejaVu e `fuser`. Rode `python3 -m unittest discover -v` numa sessão gráfica ou com Xvfb. A suíte usa arquivos temporários e usa simulação nas operações com o ESP32. O utilitário `python3 assets/themes/validar.py --studio .` verifica a coleção, seus limites e o protocolo.

Em um **Pull Request**, descreva o cenário resolvido, os testes executados e, para mudanças na interface, inclua capturas. Firmware, pacotes compilados e artefatos de distribuição ficam fora do histórico normal, com a imagem de firmware de referência mantida junto ao código.
