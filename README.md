# Stellar Monitor Studio

Editor de temas e monitor de sensores para o visor circular **GC9A01 de 240 × 240** da **AMD BC250**, com receptor **ESP32-C3**. O Studio alterna as informações ao vivo com uma animação gravada no visor. Depois de aplicar a programação, o serviço de usuário pode atualizar o visor mesmo com o editor fechado.

## Instalação

Escolha o instalador em **Assets** da versão apropriada: [v1.0.1 estável (CachyOS / Arch)](https://github.com/rircky/stellar-monitor-studio/releases/tag/v1.0.1) ou [v1.0.2 (pré-release Bazzite)](https://github.com/rircky/stellar-monitor-studio/releases/tag/v1.0.2). Os links **Source code** da página contêm o projeto para desenvolvimento.

| Seu sistema | Arquivo | O que o instalador faz |
| --- | --- | --- |
| **CachyOS / Arch Linux** | `stellar-monitor-studio-1.0.1-cachyos.tar.gz` | Instala o pacote e resolve as dependências com o pacman. Usa sudo somente para essa etapa. |
| **Bazzite x86_64** | `stellar-monitor-studio-1.0.2-bazzite-x86_64.tar.gz` | Instala no perfil do usuário com Python, Tkinter e dependências incluídos. Instala offline sem sudo; pede sudo somente se for autorizada uma correção do grupo serial. Não modifica a imagem do sistema nem grava firmware por padrão. |

Extraia o arquivo, abra um terminal na pasta extraída e execute:

```bash
bash instalar.sh
```

Depois, abra **Stellar Monitor Studio** no menu de aplicativos. Na primeira configuração do hardware, conecte o visor e use **Dispositivo → Conexão → Cadastrar ESP32**. Com o firmware compatível instalado, vá para **Visor → Programação**, selecione tema e animação e use **Enviar informações e animação**.

- [Instalação passo a passo, cadastro e atualização de firmware](docs/INSTALACAO.md)
- [Manual do usuário em PDF](docs/Manual-Stellar-Monitor-Studio-v1.0.1.pdf)
- [Notas da versão 1.0.2](docs/RELEASE-1.0.2.md)
- [Notas da versão 1.0.1](docs/RELEASE-1.0.1.md)

## Recursos

- Editor em camadas com texto, imagens, formas, arcos, barras e indicadores.
- Sensores reais ou simulados no editor, com formatação, cores condicionais, brilho e intermitência.
- Biblioteca com 20 temas de fábrica e 20 animações. Temas oficiais podem servir de base para cópias editáveis.
- Testes RGB565, exportação PNG/STF1 e programação independente do editor.

## Desenvolvimento

O código do editor é Python com Tkinter e Pillow. O firmware, o protocolo, a estrutura do serviço e o processo de empacotamento estão no [guia técnico](docs/ARQUITETURA.md). Consulte [CONTRIBUTING.md](CONTRIBUTING.md) para executar testes e enviar melhorias.

O código do projeto usa a licença [MIT](LICENSE). Os componentes de terceiros mantêm suas próprias licenças. As licenças das fontes distribuídas ficam em [fontes/licencas](fontes/licencas/).

Consulte também os [componentes de terceiros](docs/TERCEIROS.md).

Para manter o repositório e publicar novas versões, consulte [Publicar no GitHub](docs/PUBLICACAO.md).
