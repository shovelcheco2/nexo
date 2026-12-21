# Nexo

[![Version](https://img.shields.io/github/v/release/shovelcheco2/nexo?label=version)](https://github.com/shovelcheco2/nexo/releases/latest)
[![Platform](https://img.shields.io/badge/platform-GNOME-informational)](#requirements)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Português](README.md)

Quick search for GNOME, inspired by macOS Spotlight. A shortcut opens a bar in
the middle of the screen to launch apps, find files, change settings and do
math without leaving the keyboard.

![Nexo searching files](docs/nexo.jpg)

- Apps, files, folders and system settings in one place
- Search inside documents: PDFs, text files and spreadsheets show up with the matching excerpt
- Search ignores accents, case and hyphens, and understands initials (`vsc` → Visual Studio Code)
- Calculator with percentages, roots and functions: `1.250 * 12%`, `√16`
- Unit conversion: `10 km`, `5 kg em lb`, `100 °F`, `2 GB em MiB`
- Dates: `hoje + 30 dias`, `dias até 25/12`, `25/12/2026 - 01/03/2026`
- Quick notes: `nota: buy bread` creates a `.txt` in `~/Notes`, compatible with [NotePlain](https://github.com/shovelcheco2/noteplain)
- Learns from use: what you open most moves up, and an empty search shows favorites and recents
- Links (`github.com`) and web search
- Files to your phone through [Duplex](https://github.com/shovelcheco2/duplex), from the actions menu (`Tab`)
- Opens in about 20 ms, because it stays ready in the background
- Follows the system light/dark theme and accent color
- Runs locally: nothing you type leaves your computer unless you choose to search the web

| Apps | Settings | Calculator |
| --- | --- | --- |
| ![Opening Firefox](docs/fire.jpg) | ![Bluetooth setting](docs/blue.jpg) | ![Percentage calculation](docs/calc.jpg) |

The interface is in Brazilian Portuguese.

## Installation

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/nexo/main/instalar.sh | bash
```

Installs to `~/.local`, no `sudo`, and starts Nexo with your session. If a
dependency is missing, the script prints the install command for Ubuntu,
Debian, Fedora or Arch. Run it again to update.

From the repository:

```bash
git clone https://github.com/shovelcheco2/nexo.git
cd nexo
./instalar.sh
```

Uninstall: `./instalar.sh --remover`, or
`curl -fsSL https://raw.githubusercontent.com/shovelcheco2/nexo/main/instalar.sh | bash -s -- --remover`.

### Keyboard shortcut

Open **Nexo** from the app grid and click **Abrir o Nexo** to record the key
combination. If it is already taken, like Alt+Space, which is bound to the
window menu by default, Nexo shows what uses it and asks before replacing it.

The shortcut is saved as a GNOME custom shortcut, under **Settings →
Keyboard**, with the command `nexo-toggle`.

### Requirements

GNOME with Python 3.10+, PyGObject 3.50+, GTK 4.12+ and libadwaita 1.5+.

| Distro          | Dependencies |
| --------------- | ------------ |
| Ubuntu / Debian | `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |
| Fedora          | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Arch            | `sudo pacman -S python-gobject gtk4 libadwaita` |

### Compatibility

| System | Status |
| --- | --- |
| Ubuntu 26.04, GNOME 50, Wayland | Tested |
| Ubuntu 25.04+, Debian 13, Fedora 41+ | Should work, not tested |
| Ubuntu 24.04 and older | Does not work (old PyGObject) |
| KDE, Xfce and other desktops | Not supported |

File search uses the GNOME index (LocalSearch, GNOME 47 and later). On older
versions, or with indexing turned off, everything else works and files just
don't show up.

## Usage

Type and the best match is already selected. With the field empty you see
your favorites and the items you opened last. Clicking outside closes the
window; when you reopen it, the last search is still there, selected, ready to
refine or overwrite.

| Key                        | Action                                     |
| -------------------------- | ------------------------------------------ |
| `↑` `↓`, `Ctrl+N` `Ctrl+P` | Navigate                                   |
| `Enter`                    | Open, or copy the calculation result       |
| `Ctrl+Enter`               | New window, or show the file in its folder |
| `Tab` or `Ctrl+K`          | All actions for the item                   |
| `Ctrl+C`                   | Copy result, path or link                  |
| `Ctrl+D`                   | Add to or remove from favorites            |
| `Ctrl+Delete`              | Remove an item from recents                |
| `Ctrl+,`                   | Preferences                                |
| `Esc`                      | Clear the search; again to close           |

### Prefixes

| Prefix            | Searches only |
| ----------------- | ------------- |
| `file:` or `arq:` | Files         |
| `app:`            | Apps          |
| `web:`            | Web           |
| `=`               | Calculator    |
| `nota:`           | New note      |

`Backspace` on an empty field removes the prefix.

### Calculator

Uses the Brazilian number format: comma for decimals and dot for thousands,
the same way it displays results. `1.250` is one thousand two hundred fifty and
`2,5` is two and a half. A dot that does not form thousands groups, as in `2.5`
or `0.125`, is read as a decimal point.

Operators: `+ - * / ^ %`, `×` `÷`, parentheses, `√` or `sqrt`, `sin`, `cos`,
`tan`, `ln`, `log`, `abs`, `exp`, `pi` and `e`. `Ctrl+C` copies with a dot
decimal, for pasting into code.

### Dates

Date math uses Portuguese words and the day/month format.

| Example                          | Result                                  |
| -------------------------------- | --------------------------------------- |
| `hoje + 30 dias`                 | Weekday and date 30 days from today     |
| `15/03/2027 + 2 meses`           | Also adds weeks, months and years       |
| `dias até 25/12`                 | Days left until a date                  |
| `dias entre 01/01/2026 e 18/12/2026` | Days between two dates              |
| `25/12 - 18/12`                  | Difference in days                      |

`Enter` copies the date as `dd/mm/yyyy`, or the number of days.

### Notes

`nota: text` creates a `text.txt` file in `~/Notes`, the
[NotePlain](https://github.com/shovelcheco2/noteplain) folder. `Enter` saves
and opens the note. If a note with the same name
exists, the new one becomes `text (2).txt`, as in NotePlain. Notes in that
folder show up in search in their own section.

With NotePlain 0.2.0 or newer installed, notes open in it. Without it, or with
**Integrações → NotePlain** turned off in the preferences, they open in the
default text editor.

### Send to phone

With [Duplex](https://github.com/shovelcheco2/duplex) 0.5.0 or newer installed
and a phone paired, files get a **Enviar para o celular** (send to phone)
action in the actions menu (`Tab`). The phone asks you to accept it, like any
Duplex transfer, unless auto-accept is on. Without Duplex, the action does not
show up.

### Documents

With four or more letters, Nexo also searches the text inside PDFs, documents,
spreadsheets and text files, and shows the excerpt where the word appears.
Content comes from the GNOME index, so only the folders it indexes are
included (by default, those in your home folder). You can turn it off in the
preferences.

### Conversions

Type a value with a unit, optionally followed by `em` or `para` ("in", "to")
and the target unit: `10 km`, `5 kg para lb`, `37 °C`, `90 min em h`,
`2 GB em MiB`. Without a target, Nexo picks the most common unit of the other
system. Length, mass, temperature, volume, area, speed, time and data.

### Favorites and history

Apps, files, folders and settings can be made favorites with `Ctrl+D`. Items
you open often, and the ones you pick for a specific search, move up the list,
but never ahead of a name typed in full. History is kept in
`~/.local/state/nexo`, only on your computer, and can be turned off or cleared
in the preferences.

### Preferences

Open them with the gear that shows up when the field is empty, from the Nexo
icon in the app grid, with `Ctrl+,` or by searching "preferências". You can
change the shortcut, pick the web search engine (DuckDuckGo, Google, Brave
Search, Startpage or Bing), turn on the translucent background, turn each
search source on or off, manage history and choose whether the typed text
stays in the field when Nexo is reopened. Choices are stored in
`~/.config/nexo/nexo.conf`.

### Search sources

Besides apps, files and math, Nexo queries the searches other apps provide to
GNOME, such as Settings and Clocks. Which ones appear follows **Settings →
Search**.

## Development

```bash
/usr/bin/python3 -m nexo     # runs from the repository without installing
python3 -m pytest tests
```

`NEXO_DEBUG=1` shows the log.

## Credits

Developed with the help of AI tools.

Spotlight and macOS are trademarks of Apple Inc. Nexo is an independent
project, not affiliated with Apple.

## License

[MIT](LICENSE)
