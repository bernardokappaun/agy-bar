from __future__ import annotations

import fcntl
import os
from pathlib import Path
import pty
import struct
import tempfile
import termios
import unittest
from unittest import mock

import agy_bar


class TestAssistedShellPureHelpers(unittest.TestCase):
    def setUp(self) -> None:
        self.projects = [("alpha-app", Path("/tmp/projects/alpha-app"))]
        self.config = agy_bar._deep_merge(agy_bar.DEFAULT_CONFIG, {})

    def test_dollar_space_routing_and_collision_safety(self) -> None:
        self.assertEqual(
            agy_bar.route_input("$ fastfetch", self.config, self.projects),
            agy_bar.AssistedShellAction(command="fastfetch"),
        )
        self.assertEqual(
            agy_bar.route_input("$ pytest --maxfail=1 -k foo", self.config, self.projects),
            agy_bar.AssistedShellAction(command="pytest --maxfail=1 -k foo"),
        )
        # Must NOT be hijacked by help or project rules
        self.assertEqual(
            agy_bar.route_input("$ help", self.config, self.projects),
            agy_bar.AssistedShellAction(command="help"),
        )
        self.assertEqual(
            agy_bar.route_input("$ p: foo", self.config, self.projects),
            agy_bar.AssistedShellAction(command="p: foo"),
        )
        # Bare `$` exits cleanly
        self.assertIsNone(agy_bar.route_input("$", self.config, self.projects))
        # No-space `$<executable>` works when the first token exists in $PATH
        self.assertEqual(
            agy_bar.route_input("$ls -la", self.config, self.projects),
            agy_bar.AssistedShellAction(command="ls -la"),
        )
        self.assertEqual(
            agy_bar.route_input("$echo hello", self.config, self.projects),
            agy_bar.AssistedShellAction(command="echo hello"),
        )
        # Currency, env-var, and non-executable prompts MUST stay normal agy prompts
        for normal in ("$100 in BRL", "$PATH is broken", "$HOME permissions", "$AAPL stock", "$nonexistent_var_xyz why"):
            self.assertEqual(
                agy_bar.route_input(normal, self.config, self.projects),
                agy_bar.RunAgyAction(prompt=normal, interactive=True),
                f"Incorrectly routed {normal!r} as shell command",
            )

    def test_assisted_child_argv_separates_command_flags(self) -> None:
        workdir = Path("/tmp/demo dir")
        child = agy_bar.build_assisted_child_argv("pytest --maxfail=1 --cwd /bad", workdir)
        self.assertIn("--exec-assisted", child)
        self.assertEqual(child[-2:], ["--", "pytest --maxfail=1 --cwd /bad"])

        parsed_wd, parsed_cmd = agy_bar._parse_exec_assisted_args(child[2:])
        self.assertEqual(parsed_cmd, "pytest --maxfail=1 --cwd /bad")
        # Non-existent /tmp/demo dir falls back safely to home
        self.assertIsInstance(parsed_wd, Path)

    def test_strip_ansi_and_carriage_return_progress_collapsing(self) -> None:
        raw = (
            "\x1b]8;;https://example.com\x1b\\link\x1b]8;;\x1b\\\r\n"
            "\x1b[31;1mERROR:\x1b[0m build failed\r\n"
            "Downloading 10%\rDownloading 50%\rDownloading 100%\r\n"
        )
        cleaned = agy_bar.strip_ansi(raw)
        self.assertEqual(cleaned, "link\nERROR: build failed\nDownloading 100%\n")

    def test_secret_redaction(self) -> None:
        sample = (
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.supersecret\n"
            "API_KEY=my-top-secret-key\n"
            'DB_PASSWORD="hunter2"\n'
            "postgres://admin:s3cr3t@db.internal:5432/app\n"
            "token ghp_1234567890abcdefghijklmno and sk-abcdef1234567890xyz\n"
        )
        redacted = agy_bar.redact_secrets(sample)
        for secret in ("eyJhbGciOiJIUzI1NiJ9", "my-top-secret-key", "hunter2", "s3cr3t", "ghp_1234567890", "sk-abcdef1234567890"):
            self.assertNotIn(secret, redacted)
        self.assertIn("[REDACTED]", redacted)

    def test_extract_error_tail_bounds_and_alt_screen(self) -> None:
        # Alternate screen TUI output is omitted cleanly
        self.assertEqual(
            agy_bar.extract_error_tail(b"\x1b[?1049hfull screen tui dump"),
            "(interactive TUI output omitted)",
        )
        # Line cap (30 lines) & per-line cap (240 chars) & total cap
        many_lines = "\n".join(f"line-{i:02d}-" + ("x" * 300) for i in range(60)).encode("utf-8")
        tail = agy_bar.extract_error_tail(many_lines, max_lines=30, max_chars=2000, max_line_chars=100)
        self.assertIn("line-59-", tail)
        self.assertNotIn("line-00-", tail)
        self.assertLessEqual(len(tail), 2050)


class TestAssistedShellHeadlessPty(unittest.TestCase):
    def _drain_fd(self, fd: int) -> bytes:
        os.set_blocking(fd, False)
        chunks: list[bytes] = []
        while True:
            try:
                data = os.read(fd, 4096)
                if not data:
                    break
                chunks.append(data)
            except BlockingIOError:
                break
        return b"".join(chunks)

    def test_exit_zero_spends_zero_tokens(self) -> None:
        cfg = agy_bar._deep_merge(agy_bar.DEFAULT_CONFIG, {"general": {"language": "en"}})
        r_out, w_out = os.pipe()
        exec_calls: list[tuple[str, list[str]]] = []
        try:
            with tempfile.TemporaryDirectory() as tmp:
                rc = agy_bar.run_assisted_session(
                    "echo hello-pty",
                    Path(tmp),
                    cfg,
                    stdin_fd=-1,
                    stdout_fd=w_out,
                    read_key_fn=lambda: "\n",
                    exec_fn=lambda b, a: exec_calls.append((b, a)),
                    shell="/bin/sh",
                )
            os.close(w_out)
            w_out = -1
            output = self._drain_fd(r_out).decode("utf-8", errors="replace")
        finally:
            if w_out >= 0:
                os.close(w_out)
            os.close(r_out)

        self.assertEqual(rc, 0)
        self.assertEqual(exec_calls, [])
        self.assertIn("hello-pty", output)
        self.assertIn("Done (exit 0)", output)

    def test_failure_non_a_key_does_not_launch_agy(self) -> None:
        cfg = agy_bar._deep_merge(agy_bar.DEFAULT_CONFIG, {"general": {"language": "en"}})
        r_out, w_out = os.pipe()
        exec_calls: list[tuple[str, list[str]]] = []
        try:
            with tempfile.TemporaryDirectory() as tmp:
                rc = agy_bar.run_assisted_session(
                    "echo boom >&2; exit 42",
                    Path(tmp),
                    cfg,
                    stdin_fd=-1,
                    stdout_fd=w_out,
                    read_key_fn=lambda: "q",
                    exec_fn=lambda b, a: exec_calls.append((b, a)),
                    shell="/bin/sh",
                )
            os.close(w_out)
            w_out = -1
            output = self._drain_fd(r_out).decode("utf-8", errors="replace")
        finally:
            if w_out >= 0:
                os.close(w_out)
            os.close(r_out)

        self.assertEqual(rc, 42)
        self.assertEqual(exec_calls, [])
        self.assertIn("boom", output)
        self.assertIn("Press [a]", output)

    def test_failure_pressing_a_launches_agy_with_redacted_tail(self) -> None:
        cfg = agy_bar._deep_merge(agy_bar.DEFAULT_CONFIG, {"general": {"language": "en"}})
        r_out, w_out = os.pipe()
        exec_calls: list[tuple[str, list[str]]] = []
        try:
            with tempfile.TemporaryDirectory() as tmp:
                rc = agy_bar.run_assisted_session(
                    "echo 'API_KEY=secret123 boom' >&2; exit 2",
                    Path(tmp),
                    cfg,
                    stdin_fd=-1,
                    stdout_fd=w_out,
                    read_key_fn=lambda: "a",
                    exec_fn=lambda b, a: exec_calls.append((b, a)),
                    shell="/bin/sh",
                )
            os.close(w_out)
            w_out = -1
        finally:
            if w_out >= 0:
                os.close(w_out)
            os.close(r_out)

        self.assertEqual(rc, 0)
        self.assertEqual(len(exec_calls), 1)
        _, argv = exec_calls[0]
        self.assertEqual(argv[1:4], ["--effort", "low", "-i"])
        prompt = argv[4]
        self.assertIn("exit code 2", prompt)
        self.assertIn("<terminal_output>", prompt)
        self.assertIn("boom", prompt)
        self.assertNotIn("secret123", prompt)
        self.assertIn("[REDACTED]", prompt)

    def test_signal_interrupts_never_offer_agy_assist(self) -> None:
        cfg = agy_bar._deep_merge(agy_bar.DEFAULT_CONFIG, {"general": {"language": "en"}})
        for sig, expected_rc in (("INT", 130), ("TERM", 143)):
            r_out, w_out = os.pipe()
            exec_calls: list[tuple[str, list[str]]] = []
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    rc = agy_bar.run_assisted_session(
                        f"kill -{sig} $$",
                        Path(tmp),
                        cfg,
                        stdin_fd=-1,
                        stdout_fd=w_out,
                        read_key_fn=lambda: "a",  # even pressing 'a' must NOT invoke agy
                        exec_fn=lambda b, a: exec_calls.append((b, a)),
                        shell="/bin/sh",
                    )
                os.close(w_out)
                w_out = -1
                output = self._drain_fd(r_out).decode("utf-8", errors="replace")
            finally:
                if w_out >= 0:
                    os.close(w_out)
                os.close(r_out)

            self.assertEqual(rc, expected_rc)
            self.assertEqual(exec_calls, [])
            self.assertIn("Interrupted", output)

    def test_pty_preserves_tty_and_window_size(self) -> None:
        outer_master, outer_slave = pty.openpty()
        try:
            # Configure 40 rows x 120 cols on outer synthetic PTY
            winsize = struct.pack("HHHH", 40, 120, 0, 0)
            fcntl.ioctl(outer_slave, termios.TIOCSWINSZ, winsize)
            with tempfile.TemporaryDirectory() as tmp:
                rc, captured = agy_bar.run_command_in_pty(
                    "python3 -c 'import os; s=os.get_terminal_size(); print(os.isatty(1), s.columns, s.lines)'",
                    Path(tmp),
                    stdin_fd=outer_slave,
                    stdout_fd=-1,
                    shell="/bin/sh",
                )
            self.assertEqual(rc, 0)
            text = agy_bar.strip_ansi(captured.decode("utf-8", errors="replace"))
            self.assertIn("True 120 40", text)
        finally:
            os.close(outer_master)
            os.close(outer_slave)

    def test_exec_assisted_bypasses_toggle_guard_pid_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "agy-bar.pid"
            with mock.patch.object(agy_bar, "_pid_file_path", return_value=pid_file):
                with mock.patch.object(agy_bar, "run_assisted_session", return_value=0) as mock_run:
                    rc = agy_bar.main(["--exec-assisted", "--cwd", tmp, "--", "true"])
            self.assertEqual(rc, 0)
            self.assertFalse(pid_file.exists())
            mock_run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
