# agy-bar

[![Tests](https://github.com/bernardokappaun/agy-bar/actions/workflows/tests.yml/badge.svg)](https://github.com/bernardokappaun/agy-bar/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A lightweight, native Wayland Spotlight-style launcher bar for the **Antigravity CLI (`agy`)**, built on top of [fuzzel](https://codeberg.org/dnkl/fuzzel) with **live COSMIC Desktop theme synchronization** and **0 MB idle RAM**.

![agy-bar demo](assets/demo.gif)

- **Zero background daemon:** launches instantly on your global hotkey and exits immediately.
- **Live system theme sync:** automatically mirrors your COSMIC Desktop Dark/Light mode, colors, corner roundness, and interface font every time you open the bar—no manual re-theming when you change system appearance.
- **Per-field manual overrides:** override any individual visual property (background, accent, border radius, font, width, etc.) in `~/.config/agy-bar/config.toml` while keeping the rest synced with your desktop.
- **Isolated `fuzzel` config:** writes its generated config to `~/.cache/agy-bar/fuzzel.ini` and never modifies your personal `~/.config/fuzzel/fuzzel.ini`.
- **Hotkey toggle:** pressing your shortcut while the bar is open cleanly closes it.
- **Assisted shell commands (`$`):** run quick terminal commands (`$fastfetch`, `$ pytest`) in a real PTY with **0 tokens on success** and 1-key `[a]` Antigravity error diagnosis (with automatic secret redaction) on failure.
- **Smart typo guard:** catches accidental typos on built-in commands or shortcut prefixes (`cofig`, `hlep`, `pp: app`) with a quick confirmation before launching a session.
- **Localized help menu (EN / PT):** choose English (`"en"`), Portuguese (`"pt"`), or automatic locale detection (`"auto"`) in `config.toml`; built-in triggers work in both languages (`help` / `ajuda`, `open project` / `abrir projeto`).
- **Zero external Python dependencies:** single stdlib-only Python 3.11+ script.

---

## Requirements

- Linux on Wayland
- [fuzzel](https://codeberg.org/dnkl/fuzzel) (`sudo dnf install fuzzel`, `sudo apt install fuzzel`, or `sudo pacman -S fuzzel`)
- Python 3.11+ (uses stdlib `tomllib`)
- [Antigravity CLI (`agy`)](https://antigravity.google)
- A terminal emulator for interactive sessions (`cosmic-term`, `ghostty`, `kitty`, `foot`, `alacritty`, `wezterm`, or `$TERMINAL`)
- Optional: `notify-send` (`libnotify`) for background completion notifications

---

## Installation

```bash
git clone https://github.com/bernardokappaun/agy-bar.git
cd agy-bar
./install.sh
```

Use `./install.sh --link` if you want `~/.local/bin/agy-bar` symlinked to your clone for local development.

`install.sh` copies `config.example.toml` to `~/.config/agy-bar/config.toml` only if it does not already exist.

### Uninstall

```bash
rm -f ~/.local/bin/agy-bar
rm -rf ~/.cache/agy-bar
# Optional: remove your personal config
# rm -rf ~/.config/agy-bar
```

---

## Setting a Global Hotkey

### COSMIC Desktop
Go to **Settings → Keyboard → View and customize shortcuts → Custom → Add**:
- **Name:** `Antigravity Bar`
- **Command:** `agy-bar` *(or `~/.local/bin/agy-bar`, optionally followed by a default working directory)*
- **Shortcut:** `Super + Shift + A` (or `Super + G`)

### Sway / Hyprland / Niri
Bind your preferred key to `agy-bar`:
```text
# Hyprland
bind = SUPER SHIFT, A, exec, agy-bar

# Sway
bindsym $mod+Shift+a exec agy-bar
```

---

## Usage & Commands

| Input | Action |
|---|---|
| `<any prompt>` | **Interactive terminal (default):** opens your terminal with `agy --effort low -i "<prompt>"` *(configurable via `default_mode`)*. |
| `> <prompt>` | **Silent background mode:** runs `agy --effort low -p "<prompt>"` in the background and sends a desktop notification when finished. |
| `$<cmd>` / `$ <cmd>` | **Assisted shell command (0 tokens on success):** runs `<cmd>` inside a real PTY in your terminal (`$fastfetch`, `$ sudo dnf update`; `$100` / `$PATH` remain normal AI prompts). On non-zero failure, press `[a]` to hand the redacted last 30 lines to `agy`—or any other key to close with 0 tokens. |
| `t: [prompt]` | **Interactive terminal override:** opens `agy -i "<prompt>"` (or bare `agy`) in your terminal *(handy if you set `default_mode = "background"`)*. |
| `p:` / `projects` / `projetos` | Opens a fuzzy picker of your discovered project directories and launches `agy` inside a terminal in that project. |
| `p: <name>` or `p: <name>: <prompt>` | Jumps straight into `<name>` (or opens the picker if ambiguous), optionally passing an initial interactive prompt. |
| `open project <name>` / `work on <name>` *(and PT: `abrir projeto <name>` / `trabalhar no projeto <name>`)* | Natural-language project triggers (optional `: <prompt>`). `work on <name>` only triggers if `<name>` matches an existing project, so normal AI prompts are never hijacked. |
| `-c` / `-c <prompt>` | **Continue last chat:** opens your terminal with `agy -c` (or `agy -c -i "<prompt>"`; also accepts `--continue`). |
| `<shortcut>: <prompt>` | Expands any custom prefix defined under `[shortcuts]` in `config.toml` (composable with `>`, `t:`, and `-c`). |
| `config` / `settings` / `configurar` | Opens `~/.config/agy-bar/config.toml` directly in your editor (`cosmic-edit`, `$VISUAL`, or configured `editor`). |
| `help` / `/help` / `?` / `ajuda` | Opens an interactive help menu listing built-in commands, your `[shortcuts]`, and global skills from `~/.gemini/config/skills/`. |

---

## Live Theming & Manual Overrides

By default (`[theme] mode = "auto"`), `agy-bar` reads your active COSMIC Desktop theme files directly on each launch (supporting both `v2` and `v1` schemas automatically):
- `com.system76.CosmicTheme.Mode/v*/is_dark` → Dark vs. Light mode
- `com.system76.CosmicTheme.{Dark,Light}/v*/background` → custom window background, text, selection, and border colors
- `com.system76.CosmicTheme.{Dark,Light}/v*/accent` → highlight/match color
- `com.system76.CosmicTheme.{Dark,Light}/v*/active_hint` & `window_hint` → active window border thickness (capped at 3px) and highlight color when enabled
- `com.system76.CosmicTheme.{Dark,Light}/v*/corner_radii` → corner roundness (`Round`, `Slightly Round`, `Square`)
- `com.system76.CosmicTk/v*/interface_font` → system interface font
- `com.system76.CosmicTk/v*/interface_density` → bar padding (`Compact`, `Standard`, `Comfortable`)

On non-COSMIC Wayland desktops, `agy-bar` falls back to detecting dark/light preference (`GTK_THEME`, `gtk-3.0/settings.ini`, or `gsettings`) with clean neutral palettes.

To customize specific visual properties while keeping everything else synced with your system, uncomment only the fields you want in `~/.config/agy-bar/config.toml`:

```toml
[theme]
mode = "auto"
background_opacity = 0.92
border_radius = 12       # overrides COSMIC corner_radii; colors & font stay synced
```

You can inspect the exact `fuzzel.ini` generated from your current system theme + overrides at any time:

```bash
agy-bar --print-fuzzel-config
```

---

## Custom Shortcuts & Language

Configure the help menu language and define personal skill/command shortcuts locally in `~/.config/agy-bar/config.toml`:

```toml
[general]
language = "en" # "en" | "pt" | "auto"

[projects]
search_dirs = ["~/projects"]
extra_dirs = ["~/notes"]
include_home_git_repos = false

[shortcuts]
notes = { command = "/my-notes-skill", description = "Search and organize personal notes" }
```

---

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Credits

- Powered by [fuzzel](https://codeberg.org/dnkl/fuzzel) by Daniel Eklöf — a fast, native Wayland application launcher and dmenu replacement.
- Designed for [COSMIC Desktop](https://github.com/pop-os/cosmic-epoch) and [Antigravity CLI](https://antigravity.google).

## License

[MIT](LICENSE)
