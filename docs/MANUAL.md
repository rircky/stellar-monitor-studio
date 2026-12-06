# Manual do Stellar Monitor Studio

**V1.0.1 · CachyOS, Bazzite e AMD BC250 · Visor circular de 240 × 240**

O Studio edita temas, mostra leituras do computador e configura a alternância entre informações e uma animação gravada no ESP32. A edição e as prévias funcionam sem o visor conectado.

- [Primeiro uso](#1-primeiro-uso)
- [Biblioteca](#2-biblioteca)
- [Editor](#3-editor)
- [Visor e animações](#4-visor-e-animações)
- [Prévia e teste](#5-prévia-e-teste)
- [Dispositivo e diagnóstico](#6-dispositivo-e-diagnóstico)
- [Arquivos e backups](#7-arquivos-e-backups)

## 1. Primeiro uso

Abra **Stellar Monitor Studio** pelo menu de aplicativos do CachyOS ou do modo Desktop do Bazzite. O instalador já configura as dependências. Para enviar ao visor, conecte o ESP32-C3, cadastre-o em **Dispositivo → Conexão → Cadastrar ESP32** e use o firmware que acompanha a versão 1.0.1 para habilitar o transporte compacto.

1. Em **Biblioteca → Temas**, escolha um tema. Por exemplo, selecione **System Overview** e veja a prévia.
2. Clique em **Usar no visor** para levar a seleção para **Visor → Programação**.
3. Escolha uma animação no painel **Animação local no ESP32**. Comece com **03-stellar-bc250.gif**, resolução **120 × 120** e **8 FPS**.
4. Configure as durações. Uma programação inicial de **15 s de informações** e **8 s de animação** facilita conferir o ciclo.
5. Conecte o ESP32, encerre qualquer envio manual em **Prévia e teste** e clique em **Enviar informações e animação**. Aguarde a confirmação na tela. O visor continua recebendo dados depois que você fecha o Studio, enquanto o computador e o serviço estiverem em execução.

O seletor **Aparência**, no canto inferior esquerdo, alterna a interface entre **Claro** e **Escuro**. Para mudar a cor exibida no visor físico, use **Cor de fundo do visor** no Editor.

## 2. Biblioteca

| Seção | O que você pode fazer |
| --- | --- |
| **Temas** | Buscar pelo nome e filtrar por origem, categoria e informação apresentada. A lista inclui **Temas de fábrica**, **Meus temas** e **Importados**. |
| **Animações** | Selecionar um GIF ou WebP animado para ver a reprodução. **Importar…** adiciona arquivos à biblioteca. **Editar programação** abre a página Visor. |
| **Fontes** | Ver amostras das fontes e importar TTF ou OTF. Para aplicar uma fonte a um elemento, use **Propriedades → Fonte** no Editor. |

Na seção **Temas**, **Original** mostra a prévia com as cores do tema. **RGB565** reproduz a quantização de cores do visor. Ambos usam dados simulados.

- **Abrir no editor** abre o tema para edição. Um tema de fábrica é aberto como documento novo, pronto para **Salvar tema** ou **Salvar como…**.
- **Duplicar** cria um tema em **Meus temas**, inclusive quando a origem é um tema de fábrica.
- **Importar…** aceita temas Stellar em JSON e os coloca em **Importados**.
- **Usar no visor** seleciona o tema na Programação. **Enviar informações e animação** aplica o ciclo.
- **Exportar** grava uma cópia JSON no local selecionado. **Renomear** altera o nome no catálogo e mantém a referência do tema. **Excluir** retira um tema pessoal ou importado do catálogo e guarda uma cópia na pasta de exclusões. Se o tema estiver programado no visor, selecione outro antes de excluir.

## 3. Editor

Use **Arquivo** para criar, abrir ou salvar uma cópia de um tema. **Salvar tema** grava o JSON editável. **Exportar PNG…** gera uma imagem do tema com os valores que aparecem na prévia naquele momento. **Desfazer** e **Refazer** percorrem o histórico de edição.

### Camadas, desenho e alinhamento

- Em **Opções**, altere a cor de fundo, mostre a grade ou ative o ajuste à grade. A grade auxilia a edição do posicionamento.
- Em **Adicionar**, crie texto e indicadores, importe uma imagem ou selecione uma ferramenta para desenhar linhas, retângulos, quadrados, elipses, círculos, triângulos, arcos e barras. Para desenhar, clique e arraste na prévia. Use **Esc** para cancelar o desenho.
- Escolha uma camada na lista ou clique no objeto no visor. Arraste para reposicionar. Clique duas vezes em um texto para editá-lo diretamente. Selecione várias camadas na lista com **Ctrl** ou **Shift**.
- Em **Organizar camadas**, suba ou desça uma camada, duplique, alterne a visibilidade, exclua ou bloqueie. Bloquear evita arrastos acidentais. Passe o ponteiro sobre um ícone para ver a função.
- Em **Alinhamento**, centralize no visor, ajuste por eixo, alinhe as bordas ou distribua itens na horizontal ou vertical.
- Use **−**, **+**, a porcentagem ou **Ajustar** para mudar o zoom do editor. O tema continua com 240 × 240.

| Atalho no Editor | Ação |
| --- | --- |
| **Ctrl+S** | Salvar tema |
| **Ctrl+Z / Ctrl+Y** | Desfazer / refazer |
| **Setas / Shift+setas** | Mover a seleção 1 / 10 pixels |
| **Delete** | Excluir a seleção |

### Propriedades e dados

Selecione um elemento para ajustar posição, tamanho, cores e opções específicas. Pressione **Enter** ou saia do campo para aplicar a edição. Formas permitem configurar borda e preenchimento. Imagens têm opacidade. Textos e indicadores têm fonte e tamanho.

- **Indicadores numéricos** mostram uma variável. Selecione a quantidade de casas decimais e a unidade completa, resumida ou oculta conforme o layout.
- **Arcos e barras** podem ter preenchimento vinculado a um sensor. Informe o mínimo e o máximo na unidade do sensor, escolha o sentido e decida se o trilho fica visível. O preenchimento permanece entre 0% e 100%.
- **Brilho (Glow)** pode ser interno, externo ou ambos. Configure cor, intensidade e dispersão. Para intensidade dinâmica, associe um sensor e informe as intensidades para os extremos.
- **Cores condicionais** usam três pontos crescentes na unidade do sensor. Em **Degradê** as cores mudam gradualmente. **Faixas** aplica uma cor por intervalo. O alvo do efeito pode variar conforme a camada.
- **Intermitência** pode variar com uma leitura para sinalizar uma condição. Ajuste o sensor e os limites nas propriedades e teste com o simulador.

No seletor acima da prévia, **Real** mostra leituras disponíveis do computador. Uma leitura indisponível aparece como **—**. **Simulado** permite desenhar e testar sem depender da situação atual da máquina. Em **Ajustar valores simulados…**, selecione uma variável e use **Aplicar**, **Indisponível**, **Restaurar variável** ou **Restaurar todas**. Esses ajustes são temporários. A programação do visor usa sensores reais.

## 4. Visor e animações

Em **Visor → Programação**, o painel **Ciclo do visor** define tema e durações. O painel **Animação local no ESP32** define arquivo, resolução e FPS. As prévias independentes, no canto inferior esquerdo de cada painel, mostram o tema com dados simulados e a animação em loop. A prévia do arquivo animado pode parecer mais fluida do que o resultado no hardware.

| Controle | O que faz |
| --- | --- |
| **Enviar informações e animação** | Valida tema e animação. Grava a animação se o conteúdo for diferente, aplica os tempos e o tema e inicia o serviço. A confirmação das informações aguarda o primeiro quadro aceito pelo ESP32. |
| **Enviar só informações** | Aplica o tema e os tempos usando a animação já gravada. Se o visor ainda não tiver uma animação, mantém as informações em exibição contínua. |
| **Enviar só animação** | Grava ou confirma o clipe selecionado. Preserva o tema, os tempos e o estado anterior do serviço. |
| **Calcular tamanho** | Converte os quadros no computador e mostra duração, quantidade de quadros e espaço ocupado. Pode ser usado com o visor desconectado. |
| **Consultar serviço** | Mostra se a atualização em segundo plano está ativa. |
| **Desativar segundo plano** | Para a atualização automática e libera a porta para testes manuais. |

A animação fica gravada na flash e é reproduzida pelo ESP32. O computador transmite os quadros de informações. O ciclo alterna entre as duas fases com os tempos definidos, contando cada fase a partir da confirmação do visor. Se a duração escolhida for maior que o clipe, ele se repete durante sua fase. Quando o ESP32 estiver alimentado e o computador deixar de atualizar as informações, o firmware pode exibir a animação local sozinho.

### Escolher ou criar uma animação

A pasta `animes/` oferece **20 animações** entre opções Stellar/BC250, ficção tecnológica e estilos retrô. Importe GIF ou WebP animado em **Biblioteca → Animações**. Para produzir arquivos próprios, consulte [o guia de animações](animes/LEIA-ME.txt), que inclui um prompt para geração por IA.

O limite é **598.000 bytes após conversão**, mesmo quando o GIF de origem é menor. Comece com **120 × 120 a 8 FPS** e use **Calcular tamanho**. Para **02-bc250-circuito.gif**, use **80 × 80 a 8 FPS** ou **120 × 120 a 5 FPS**. Se o tamanho exceder o limite, reduza a resolução, a taxa de quadros ou a duração do clipe. Mantenha os elementos importantes perto do centro para favorecer a leitura no visor circular.

Se a gravação da animação for confirmada e a aplicação da programação falhar depois, o Studio tenta restaurar a programação anterior. A animação recém-gravada pode continuar ativa no ESP32. Confira a mensagem da operação antes de reenviar.

## 5. Prévia e teste

Esta área é para conferir no computador ou no visor físico o tema que está aberto no **Editor**. Para testes USB, use **Desativar segundo plano** na Programação para liberar a porta. Depois do teste, volte a **Enviar informações e animação** para restabelecer o ciclo.

| Controle | O que faz |
| --- | --- |
| **Atualizar quadro** | Captura o tema atual, com a fonte Real ou Simulado do Editor, em RGB565. |
| **Exportar STF1** | Salva o quadro para diagnóstico. Para uma imagem comum, use **Editor → Arquivo → Exportar PNG…**. |
| **Enviar por USB** | Exibe o quadro capturado no ESP32 e informa a confirmação. |
| **Iniciar contínuo / Parar contínuo** | Envia quadros atualizados durante um teste manual e depois libera a porta. |
| **Salvar quadro offline no visor** | Grava o quadro estático usado como reserva quando a animação local estiver indisponível. |

## 6. Dispositivo e diagnóstico

- **Conexão** permite cadastrar o visor esperado e mostra o USB detectado, o estado do serviço, a porta, a disponibilidade do esptool e a ocupação visível. **Atualizar** refaz a consulta. **Copiar relatório** copia o painel atual.
- **Sensores** mostra os valores reais, as fontes e a qualidade das leituras. Use esse painel se uma informação aparecer como **—**.
- **Backups e recuperação** lista backups conhecidos. Em **Abrir pasta…**, aponte para a pasta do backup. **Verificar e preparar recuperação** valida os arquivos e gera um relatório de recuperação.

| Situação | O que conferir |
| --- | --- |
| ESP32 indisponível | Confira a conexão USB e atualize **Dispositivo → Conexão**. |
| Porta ocupada | Encerre **Iniciar contínuo** ou o aplicativo que está usando a porta. Para testes manuais, desative o serviço do visor. |
| Animação acima do limite | Reduza resolução ou FPS e volte a **Calcular tamanho**. |
| Informações desatualizadas | Consulte o serviço e confira a aba **Sensores**. O modo Simulado do Editor só altera a prévia. |
| ESP32 não confirmou o modo gerenciado | Confira se o firmware compatível V0.7.8 está instalado. |
| Falha ao aplicar | Leia a mensagem do Studio e consulte `journalctl --user -u stellar-visor.service -n 40`. |

## 7. Arquivos e backups

- Os temas novos por padrão ficam em `${XDG_DATA_HOME:-$HOME/.local/share}/stellar-monitor-studio/temas/`. Temas importados ficam em `importados/`, e os excluídos pelo catálogo ficam em `excluidos/`. A pasta `temas/` da instalação continua disponível para temas antigos.
- Na versão instalada, as animações, as fontes e os ajustes ficam em `runtime/` dentro da pasta de dados do Studio. O instalador recupera os dados da versão configurada no serviço. Ao salvar temas, as fontes personalizadas usadas podem ser incorporadas ao JSON.
- A atualização de firmware guarda o backup integral, a cópia de `app0` e os registros em `${XDG_STATE_HOME:-$HOME/.local/state}/stellar-monitor-studio/firmware-backups/`. Mantenha esse backup e os backups anteriores.
- A programação do visor fica em `programacao.json`. O Studio guarda a referência da animação em `animacao-local.json` após a confirmação da gravação.
- Ao sobrescrever um arquivo de tema, o Studio guarda uma cópia com extensão `.bak`. Para recuperar uma versão anterior de um tema, copie o backup para um nome novo com extensão `.json` e abra no Editor.
