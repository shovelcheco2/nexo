# Nexo

[![Versão](https://img.shields.io/github/v/release/shovelcheco2/nexo?label=vers%C3%A3o)](https://github.com/shovelcheco2/nexo/releases/latest)
[![Plataforma](https://img.shields.io/badge/plataforma-GNOME-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

[English](README.en.md)

Busca rápida para o GNOME, inspirada no Spotlight do macOS. Um atalho abre uma
barra no meio da tela para abrir apps, achar arquivos, mudar configurações e
fazer contas sem tirar as mãos do teclado.

![Nexo buscando arquivos](docs/nexo.jpg)

- Aplicativos, arquivos, pastas e configurações do sistema num lugar só
- Busca que ignora acentos, maiúsculas e hífens e entende iniciais (`vsc` → Visual Studio Code)
- Calculadora no formato brasileiro: `1.250 * 12%`, `1.234,5 / 3`, `√16`
- Links (`github.com`) e pesquisa na web
- Abre em cerca de 20 ms, porque fica pronto em segundo plano
- Tema claro e escuro e cor de destaque do sistema
- Funciona só no computador: nada do que você digita sai dele, a não ser que escolha pesquisar na web

| Apps | Configurações | Calculadora |
| --- | --- | --- |
| ![Abrindo o Firefox](docs/fire.jpg) | ![Configuração de Bluetooth](docs/blue.jpg) | ![Cálculo com porcentagem](docs/calc.jpg) |

## Instalação

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/nexo/main/instalar.sh | bash
```

Instala em `~/.local`, sem `sudo`, e deixa o Nexo iniciando junto com a sessão.
Se faltar alguma dependência, o script mostra o comando para Ubuntu, Debian,
Fedora ou Arch. Rode de novo para atualizar.

Pelo repositório:

```bash
git clone https://github.com/shovelcheco2/nexo.git
cd nexo
./instalar.sh
```

Desinstalar: `./instalar.sh --remover`, ou
`curl -fsSL https://raw.githubusercontent.com/shovelcheco2/nexo/main/instalar.sh | bash -s -- --remover`.

### Atalho de teclado

O GNOME não deixa um app criar atalhos sozinho. Em **Configurações → Teclado →
Ver e personalizar atalhos → Atalhos personalizados**, adicione um com o
comando `~/.local/bin/nexo-toggle`, escrito com o caminho completo
(`/home/seu-usuario/.local/bin/nexo-toggle`).

Alt+Space vem ocupado pelo menu da janela. Para usar essa combinação, libere
antes:

```bash
gsettings set org.gnome.desktop.wm.keybindings activate-window-menu "[]"
```

Para voltar ao padrão: `gsettings reset org.gnome.desktop.wm.keybindings activate-window-menu`.

### Requisitos

GNOME com Python 3.10+, PyGObject 3.50+, GTK 4.12+ e libadwaita 1.5+.

| Distro          | Dependências |
| --------------- | ------------ |
| Ubuntu / Debian | `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |
| Fedora          | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Arch            | `sudo pacman -S python-gobject gtk4 libadwaita` |

### Compatibilidade

| Sistema | Situação |
| --- | --- |
| Ubuntu 26.04, GNOME 50, Wayland | Testado |
| Ubuntu 25.04+, Debian 13, Fedora 41+ | Deve funcionar, não testado |
| Ubuntu 24.04 e anteriores | Não funciona (PyGObject antigo) |
| KDE, Xfce e outros ambientes | Não suportado |

A busca de arquivos usa o índice do GNOME (LocalSearch, GNOME 47 em diante).
Em versões mais antigas, ou com a indexação desligada, o resto funciona e só
os arquivos não aparecem.

## Uso

Digite e o melhor resultado já vem selecionado. Clicar fora fecha a janela, e
ao reabrir a última busca continua lá, selecionada, para refinar ou digitar
por cima.

| Tecla                      | Ação                                         |
| -------------------------- | -------------------------------------------- |
| `↑` `↓`, `Ctrl+N` `Ctrl+P` | Navegar                                      |
| `Enter`                    | Abrir, ou copiar o resultado da conta        |
| `Ctrl+Enter`               | Nova janela, ou mostrar o arquivo na pasta   |
| `Tab` ou `Ctrl+K`          | Todas as ações do item                       |
| `Ctrl+C`                   | Copiar resultado, caminho ou link            |
| `Esc`                      | Limpar a busca; de novo, fechar              |

### Prefixos

| Prefixo           | Busca só em  |
| ----------------- | ------------ |
| `file:` ou `arq:` | Arquivos     |
| `app:`            | Aplicativos  |
| `web:`            | Web          |
| `=`               | Calculadora  |

`Backspace` com o campo vazio tira o prefixo.

### Calculadora

Segue o formato brasileiro: vírgula para decimais e ponto para milhar, igual
ao que ela mostra. `1.250` é mil duzentos e cinquenta e `2,5` é dois e meio.
Ponto que não forma grupos de milhar, como em `2.5` ou `0.125`, é lido como
decimal.

Operações: `+ - * / ^ %`, `×` `÷`, parênteses, `√` ou `sqrt`, `sin`, `cos`,
`tan`, `ln`, `log`, `abs`, `exp`, `pi` e `e`. `Ctrl+C` copia com ponto
decimal, para colar em código.

### Fontes de busca

Além de apps, arquivos e contas, o Nexo consulta as buscas que outros apps
oferecem ao GNOME, como Configurações e Relógios. As que aparecem seguem
**Configurações → Pesquisar**.

## Desenvolvimento

```bash
/usr/bin/python3 -m nexo     # roda sem instalar, de dentro do repositório
python3 -m pytest tests
```

`NEXO_DEBUG=1` mostra o log.

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

Spotlight e macOS são marcas da Apple Inc. O Nexo é um projeto independente,
sem ligação com a Apple.

## Licença

[MIT](LICENSE)
