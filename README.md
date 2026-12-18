# Nexo

[![Plataforma](https://img.shields.io/badge/plataforma-GNOME-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

Busca rápida para o GNOME: um atalho abre uma barra no meio da tela para abrir
apps, achar arquivos, mudar configurações e fazer contas sem tirar as mãos do
teclado.

- Aplicativos, arquivos e pastas, configurações do sistema
- Busca que ignora acentos, maiúsculas e hífens, e entende iniciais (`vsc` → Visual Studio Code)
- Calculadora no formato brasileiro (`1.234,5 * 3`, `200*10%`, `√16`)
- Links (`github.com`) e pesquisa na web
- Abre em cerca de 20 ms, porque fica aberto em segundo plano
- Feito em Python com GTK 4 e libadwaita

## Instalação

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/nexo/main/instalar.sh | bash
```

Instala em `~/.local`, sem `sudo`, e inicia junto com a sessão. Rode de novo
para atualizar.

Pelo repositório:

```bash
git clone https://github.com/shovelcheco2/nexo.git
cd nexo
./instalar.sh
```

Sem instalar: `/usr/bin/python3 -m nexo` dentro da pasta do repositório.

Desinstalar: `./instalar.sh --remover`.

### Atalho de teclado

O GNOME não deixa um app registrar atalho sozinho. Em **Configurações →
Teclado → Ver e personalizar atalhos → Atalhos personalizados**, adicione um
com o comando `~/.local/bin/nexo-toggle` (caminho completo, com o seu usuário).

Alt+Space já vem ocupado pelo menu da janela. Para usar essa combinação, libere
antes:

```bash
gsettings set org.gnome.desktop.wm.keybindings activate-window-menu "[]"
```

Para voltar ao padrão: `gsettings reset org.gnome.desktop.wm.keybindings activate-window-menu`.

### Requisitos

GNOME em Wayland, Python 3.10+, GTK 4.12+ e libadwaita 1.5+. Testado no
Ubuntu 26.04 com GNOME 50.

| Distro          | Dependências |
| --------------- | ------------ |
| Ubuntu / Debian | `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |
| Fedora          | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Arch            | `sudo pacman -S python-gobject gtk4 libadwaita` |

A busca de arquivos usa o índice do GNOME (LocalSearch, antigo Tracker). Sem
ele, só não aparecem arquivos.

## Uso

Digite e o melhor resultado já fica selecionado. A janela fecha ao clicar fora.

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

### Fontes de busca

Além de apps, arquivos e contas, o Nexo consulta as buscas que outros apps
oferecem ao GNOME, como Configurações, Caracteres e Relógios. Quais aparecem
segue **Configurações → Pesquisar**.

## Desenvolvimento

```bash
python3 -m pytest tests
NEXO_DEBUG=1 python3 -m nexo
```

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

## Licença

[MIT](LICENSE)
