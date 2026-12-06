# Stellar Theme Collection — V1.0

Coleção de 20 temas originais, editáveis por camada, para Stellar Monitor Studio.
Referência de compatibilidade: V0.5.1, esquema JSON 2, visor circular 240 × 240.

## Conteúdo
- `themes/`: 20 JSONs nativos, sem dependência de imagens externas.
- `previews/`: 20 PNGs gerados pelo motor original, com dados simulados.
- `rgb565/`: 20 prévias com quantização RGB565 do laboratório STF1.
- `manifest.json`: IDs estáveis, nomes, famílias, descrições, variáveis, caminhos relativos e SHA-256 dos JSONs originais.
- `catalogo.html`: catálogo offline, com busca e alternância entre os modos de prévia.
- `galeria.png`: visão geral dos 20 temas.
- `validar.py`: validação offline usando o motor da aplicação.

## Uso agora
Extraia o pacote em uma pasta separada. No Studio, clique em **Abrir**, navegue até `themes/` e escolha um JSON. Para personalizar um modelo, use **Salvar como** em outra pasta: mantenha os arquivos da coleção intactos. Os valores dos PNGs são simulados; com a fonte Real, o aplicativo utiliza a aquisição existente. Sensores não disponíveis aparecem como —; barras mantêm o trilho sem preenchimento. Nenhum tema cria sensores novos. As temperaturas de referência das cores são ilustrativas, não limites de segurança.

## Integração futura no empacotamento
Copie a pasta completa `stellar-theme-pack-v1.0/` como recurso da aplicação (ex.: `assets/theme-pack/`). Não sobrescreva a pasta de temas pessoais. Use `manifest.json` para construir a biblioteca nativa, agrupando por `category`, mostrando `preview` e carregando `theme` mediante confirmação do usuário. Resolva caminhos relativos à pasta do manifesto, não ao diretório de trabalho. Ao aplicar um tema de fábrica, carregue uma cópia em memória e trate-a como novo documento sem caminho de gravação; preserve o original e solicite Salvar como. Os hashes correspondem ao pacote original, não às cópias personalizadas.

## Verificação local
Na instalação do Studio, execute (ajuste os caminhos):

```bash
python3 /caminho/stellar-theme-pack-v1.0/validar.py --studio /caminho/stellar-monitor-studio
```

O script apenas lê os recursos e importa os módulos do motor gráfico; não usa a porta serial, esptool ou systemctl. As três fontes utilizadas já são as previstas na V0.5.1 (DejaVu Sans, Bold e Mono); nenhuma fonte é distribuída neste pacote. A modernização UI/UX e expansão das fontes ficam para a etapa final.

## Limites de validação
Validado offline com o motor da V0.5.1, incluindo amostras, extremos numéricos e ausência de leitura. A transferência para o display físico depende do novo firmware; este pacote não modifica o firmware, serviço original ou código do Studio. O catálogo HTML é independente do editor, não instala nem aplica temas automaticamente. A revisão corrente do projeto local no Codex não foi acessada.
