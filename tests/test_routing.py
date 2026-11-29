from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import agy_bar


class TestRoutingAndHelp(unittest.TestCase):
    def setUp(self) -> None:
        self.projects = [
            ("alpha-app", Path("/tmp/projects/alpha-app")),
            ("beta-tools", Path("/tmp/projects/beta-tools")),
        ]
        self.config = agy_bar._deep_merge(
            agy_bar.DEFAULT_CONFIG,
            {
                "shortcuts": {
                    "doc": "/docs-helper",
                    "docs": {
                        "command": "/full-docs",
                        "description": "Search project documentation",
                    },
                }
            },
        )

    def test_help_triggers_en_and_pt(self) -> None:
        for trigger in ("help", "HELP", "/help", "!help", "?", "ajuda", "/ajuda", "!ajuda"):
            action = agy_bar.route_input(trigger, self.config, self.projects)
            self.assertIsInstance(action, agy_bar.HelpAction, f"Failed for {trigger!r}")

    def test_config_triggers_en_and_pt(self) -> None:
        for trigger in ("config", "/config", "configs", "settings", "/settings", "prefs", "configurar", "/configurar"):
            action = agy_bar.route_input(trigger, self.config, self.projects)
            self.assertIsInstance(action, agy_bar.ConfigAction, f"Failed for {trigger!r}")

    def test_help_entries_selectable_language_en_pt_and_auto(self) -> None:
        # Default is English only and compact enough for the 56-char bar
        default_entries = agy_bar.build_help_entries(self.config, home_dir=Path("/nonexistent"))
        joined_en = "\n".join(line for _, line in default_entries)
        self.assertIn(">        —  Run in background", joined_en)
        self.assertIn("$        —  Run shell cmd (agy on error)", joined_en)
        self.assertIn("Open project", joined_en)
        self.assertIn("Continue last chat", joined_en)
        self.assertIn("Edit settings", joined_en)
        self.assertNotIn("Abrir projeto", joined_en)
        self.assertIn("docs:", joined_en)
        self.assertIn("Search project documentation", joined_en)
        for _, line in default_entries[:5]:
            self.assertLessEqual(len(line), 44, f"Help entry too wide: {line!r}")

        # Portuguese selected explicitly
        pt_cfg = agy_bar._deep_merge(self.config, {"general": {"language": "pt"}})
        pt_entries = agy_bar.build_help_entries(pt_cfg, home_dir=Path("/nonexistent"))
        joined_pt = "\n".join(line for _, line in pt_entries)
        self.assertIn(">        —  Rodar em segundo plano", joined_pt)
        self.assertIn("$        —  Rodar no terminal (agy se erro)", joined_pt)
        self.assertIn("Abrir projeto", joined_pt)
        self.assertIn("Continuar última conversa", joined_pt)
        self.assertIn("Editar configurações", joined_pt)
        self.assertNotIn("Open project", joined_pt)
        for _, line in pt_entries[:5]:
            self.assertLessEqual(len(line), 44, f"Help entry too wide: {line!r}")

        # Auto follows LANG
        auto_cfg = agy_bar._deep_merge(self.config, {"general": {"language": "auto"}})
        with mock.patch.dict(os.environ, {"LANG": "pt_BR.UTF-8"}, clear=False):
            self.assertEqual(agy_bar.resolve_language(auto_cfg), "pt")
        with mock.patch.dict(os.environ, {"LANG": "en_US.UTF-8", "LC_ALL": "", "LC_MESSAGES": ""}, clear=False):
            self.assertEqual(agy_bar.resolve_language(auto_cfg), "en")

    def test_editor_argv_gui_and_tui(self) -> None:
        cfg_file = Path("/tmp/agy-bar/config.toml")
        # Auto prefers GUI editor (cosmic-edit) over default TUI $EDITOR
        argv_gui = agy_bar.build_editor_argv(
            "auto",
            cfg_file,
            which_fn=lambda name: "/usr/bin/cosmic-edit" if name == "cosmic-edit" else None,
            env={"EDITOR": "/usr/bin/nano"},
        )
        self.assertEqual(argv_gui, ["/usr/bin/cosmic-edit", str(cfg_file)])

        # Explicit TUI editor wraps in terminal
        argv_tui = agy_bar.build_editor_argv(
            "nvim",
            cfg_file,
            terminal_setting="cosmic-term",
            which_fn=lambda name: "/usr/bin/cosmic-term" if name == "cosmic-term" else None,
            env={},
        )
        self.assertEqual(
            argv_tui,
            ["cosmic-term", "-w", str(cfg_file.parent), "--", "nvim", str(cfg_file)],
        )

        # Explicit GUI editor spawns directly
        argv_code = agy_bar.build_editor_argv("code --reuse-window", cfg_file, env={})
        self.assertEqual(argv_code, ["code", "--reuse-window", str(cfg_file)])

    def test_explicit_project_prefixes(self) -> None:
        self.assertEqual(
            agy_bar.route_input("p:", self.config, self.projects),
            agy_bar.ProjectAction(query="", prompt=""),
        )
        self.assertEqual(
            agy_bar.route_input("projects", self.config, self.projects),
            agy_bar.ProjectAction(query="", prompt=""),
        )
        self.assertEqual(
            agy_bar.route_input("p: alpha-app: Fix Build Errors", self.config, self.projects),
            agy_bar.ProjectAction(query="alpha-app", prompt="Fix Build Errors"),
        )

    def test_english_natural_phrases_and_hijack_prevention(self) -> None:
        for phrase, exp_q, exp_p in (
            ("open project alpha-app: Add Tests", "alpha-app", "Add Tests"),
            ("let's work on the project alpha-app: Refactor", "alpha-app", "Refactor"),
            ("can you open my repo beta-tools please", "beta-tools", ""),
            ("switch to beta-tools: fix bug", "beta-tools", "fix bug"),
            ("work on alpha-app: Refactor parser", "alpha-app", "Refactor parser"),
            ("list projects", "", ""),
        ):
            self.assertEqual(
                agy_bar.route_input(phrase, self.config, self.projects),
                agy_bar.ProjectAction(query=exp_q, prompt=exp_p),
                f"Failed for {phrase!r}",
            )
        # Non-project phrases MUST NOT be hijacked (defaults to interactive terminal)
        for normal_prompt in (
            "work on a regex for nginx logs",
            "switch to dark mode",
            "create a new project in rust",
            "explain the project structure",
        ):
            self.assertEqual(
                agy_bar.route_input(normal_prompt, self.config, self.projects),
                agy_bar.RunAgyAction(prompt=normal_prompt, interactive=True),
                f"Incorrectly hijacked {normal_prompt!r}",
            )

    def test_portuguese_natural_phrases_and_hijack_prevention(self) -> None:
        for phrase, exp_q, exp_p in (
            ("vamos trabalhar no projeto alpha-app: revisar bugs", "alpha-app", "revisar bugs"),
            ("abra o projeto alpha-app", "alpha-app", ""),
            ("por favor abre o repositório beta-tools agora", "beta-tools", ""),
            ("bora mexer no alpha-app", "alpha-app", ""),
            ("voltar pro beta-tools: ajustar tema", "beta-tools", "ajustar tema"),
            ("meus projetos", "", ""),
        ):
            self.assertEqual(
                agy_bar.route_input(phrase, self.config, self.projects),
                agy_bar.ProjectAction(query=exp_q, prompt=exp_p),
                f"Failed for {phrase!r}",
            )
        # Non-project PT prompts fall through to agy
        for normal_prompt in (
            "quero trabalhar em um resumo de fisica",
            "criar um projeto novo em python",
            "explicar o projeto de lei",
        ):
            self.assertEqual(
                agy_bar.route_input(normal_prompt, self.config, self.projects),
                agy_bar.RunAgyAction(prompt=normal_prompt, interactive=True),
                f"Incorrectly hijacked {normal_prompt!r}",
            )

    def test_interactive_continue_default_mode_and_shortcuts(self) -> None:
        # Default plain prompt opens interactive terminal & longest shortcut key (`docs:` vs `doc:`) wins
        act = agy_bar.route_input("docs: explain theme sync", self.config, self.projects)
        self.assertEqual(
            act,
            agy_bar.RunAgyAction(prompt="/full-docs explain theme sync", interactive=True),
        )
        # `>` forces background mode
        bg_act = agy_bar.route_input("> docs: explain theme sync", self.config, self.projects)
        self.assertEqual(
            bg_act,
            agy_bar.RunAgyAction(prompt="/full-docs explain theme sync", interactive=False),
        )
        self.assertIsNone(agy_bar.route_input(">", self.config, self.projects))
        # Continue last chat (`-c`, `--continue`, `-c <prompt>`)
        for trigger in ("-c", "-C", "--continue", "continue", "continuar"):
            self.assertEqual(
                agy_bar.route_input(trigger, self.config, self.projects),
                agy_bar.ContinueAction(prompt=""),
            )
        self.assertEqual(
            agy_bar.route_input("-c doc: follow up", self.config, self.projects),
            agy_bar.ContinueAction(prompt="/docs-helper follow up"),
        )
        self.assertEqual(
            agy_bar.route_input("--continue summarize this", self.config, self.projects),
            agy_bar.ContinueAction(prompt="summarize this"),
        )
        # `default_mode = "background"` makes plain prompts background, `t:` forces interactive
        bg_cfg = agy_bar._deep_merge(self.config, {"general": {"default_mode": "background"}})
        self.assertEqual(
            agy_bar.route_input("explain git rebase", bg_cfg, self.projects),
            agy_bar.RunAgyAction(prompt="explain git rebase", interactive=False),
        )
        self.assertEqual(
            agy_bar.route_input("t: doc: quick lookup", bg_cfg, self.projects),
            agy_bar.RunAgyAction(prompt="/docs-helper quick lookup", interactive=True),
        )
        self.assertEqual(
            agy_bar.route_input("t:", bg_cfg, self.projects),
            agy_bar.RunAgyAction(prompt="", interactive=True),
        )

    def test_typo_suggestions_and_false_positive_safety(self) -> None:
        # Obvious built-in typos are caught
        self.assertEqual(agy_bar.suggest_typo_correction("cofig", self.config), "config")
        self.assertEqual(agy_bar.suggest_typo_correction("hlep", self.config), "help")
        self.assertEqual(agy_bar.suggest_typo_correction("ajdua", self.config), "ajuda")
        self.assertEqual(agy_bar.suggest_typo_correction("proejtos", self.config), "projetos")

        # Unknown prefix typos (including doubled single-letter prefixes & custom shortcuts)
        self.assertEqual(agy_bar.suggest_typo_correction("pp: alpha-app", self.config), "p: alpha-app")
        self.assertEqual(agy_bar.suggest_typo_correction("tt: follow up", self.config), "t: follow up")
        self.assertEqual(agy_bar.suggest_typo_correction("docss: query", self.config), "docs: query")

        # Normal prompts, greetings, and URLs MUST NOT trigger typo confirmation
        for safe_input in (
            "hello",
            "hi",
            "explain python decorators",
            "https://github.com/bernardokappaun/agy-bar",
            "note: remember to buy coffee",
            "docs: valid shortcut",
        ):
            self.assertIsNone(
                agy_bar.suggest_typo_correction(safe_input, self.config),
                f"False positive typo suggestion for {safe_input!r}",
            )

    def test_terminal_argv_builder(self) -> None:
        workdir = Path("/tmp/demo dir")
        child = ["/usr/bin/agy", "--effort", "low", "-i", "fix $(rm -rf /)"]

        argv_cosmic = agy_bar.build_terminal_argv(
            "auto",
            workdir,
            child,
            which_fn=lambda name: "/usr/bin/cosmic-term" if name == "cosmic-term" else None,
        )
        self.assertEqual(argv_cosmic, ["/usr/bin/cosmic-term", "-w", str(workdir), "--", *child])

        argv_wez = agy_bar.build_terminal_argv(
            "wezterm",
            workdir,
            child,
        )
        self.assertEqual(argv_wez, ["wezterm", "start", "--cwd", str(workdir), "--", *child])

        argv_custom = agy_bar.build_terminal_argv("kitty --single-instance", workdir, child)
        self.assertEqual(argv_custom, ["kitty", "--single-instance", "-e", *child])

    def test_project_discovery_depth_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "projects" / "app-one").mkdir(parents=True)
            (home / "projects" / ".hidden").mkdir(parents=True)
            (home / "notes").mkdir(parents=True)
            (home / "my-repo" / ".git").mkdir(parents=True)
            (home / ".secret-repo" / ".git").mkdir(parents=True)

            cfg = agy_bar._deep_merge(
                agy_bar.DEFAULT_CONFIG,
                {
                    "projects": {
                        "search_dirs": ["~/projects"],
                        "extra_dirs": ["~/notes"],
                        "include_home_git_repos": True,
                    }
                },
            )
            found = agy_bar.discover_projects(cfg, home_dir=home)
            names = [name for name, _ in found]
            self.assertEqual(names, ["app-one", "my-repo", "notes"])


if __name__ == "__main__":
    unittest.main()
