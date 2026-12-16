"""Cross-platform web-window server & PTY/Pipe bridge for DTSS and GE-265.

Provides a zero-dependency local HTTP + Server-Sent Events (SSE) backend
allowing Windows, Linux, and macOS users to run `dtss.py` and `ge265.py` inside
a simulated CRT terminal or Model 33 ASR Teletype window with audio playback.
"""

from __future__ import annotations

import codecs
import json
import os
import queue
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

try:
    import fcntl
    import pty
    import struct
    import termios
    HAS_POSIX_PTY = True
except ImportError:
    fcntl = None  # type: ignore[assignment]
    pty = None  # type: ignore[assignment]
    struct = None  # type: ignore[assignment]
    termios = None  # type: ignore[assignment]
    HAS_POSIX_PTY = False

REPO_ROOT = Path(__file__).resolve().parent.parent
UI_HTML_PATH = Path(__file__).resolve().parent / "webapp_ui.html"
AUDIO_PLAY_RE = re.compile(
    r"(?:SYNTHESIZED |DXPL DDS AUDIO RENDERED: ).*?->\s*([^\r\n]+\.wav)"
)
SAFE_WAV_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.wav$")


class EmulatorBridge:
    """Manages the active DTSS or GE-265 child process via POSIX PTY or pipe."""

    def __init__(
        self,
        *,
        data_dir: Optional[str] = None,
        force_pipe: bool = False,
    ) -> None:
        self.data_dir = (
            Path(data_dir).expanduser()
            if data_dir
            else (Path.home() / ".dtss")
        )
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.audio_dir = self.data_dir / "audio"
        self.force_pipe = force_pipe

        self._lock = threading.RLock()
        self._subscribers: List[queue.Queue[Optional[Dict[str, Any]]]] = []
        self._proc: Optional[subprocess.Popen[bytes]] = None
        self._master_fd: Optional[int] = None
        self._reader_thread: Optional[threading.Thread] = None
        self._reader_stop: Optional[threading.Event] = None
        self._using_pty = False
        self._pipe_line_buf = ""
        self._line_scan_buf = ""
        self._replay_chunks: List[str] = []
        self._replay_size = 0

        self.running = False
        self.system = "dtss"
        self.auto_demo = True
        self.last_status = "READY"

    def subscribe(self) -> queue.Queue[Optional[Dict[str, Any]]]:
        q: queue.Queue[Optional[Dict[str, Any]]] = queue.Queue()
        with self._lock:
            self._subscribers.append(q)
        return q

    def subscribe_with_replay(self) -> Tuple[queue.Queue[Optional[Dict[str, Any]]], str]:
        q: queue.Queue[Optional[Dict[str, Any]]] = queue.Queue()
        with self._lock:
            replay = "".join(self._replay_chunks)
            self._subscribers.append(q)
        return q, replay

    def unsubscribe(self, q: queue.Queue[Optional[Dict[str, Any]]]) -> None:
        with self._lock:
            try:
                self._subscribers.remove(q)
            except ValueError:
                pass

    def close_all_subscribers(self) -> None:
        with self._lock:
            for q in self._subscribers:
                q.put(None)

    def status_dict(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "running": self.running,
                "system": self.system,
                "auto_demo": self.auto_demo,
                "mode": "pty" if self._using_pty else "pipe",
                "status": self.last_status,
                "data_dir": str(self.data_dir),
            }

    def start(self, system: str = "dtss", *, auto_demo: bool = True) -> Dict[str, Any]:
        norm_sys = "ge265" if system.lower() in ("ge265", "1965") else "dtss"
        self.stop()

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["TERM"] = "dumb"
        env["LC_ALL"] = "en_US.UTF-8"
        env["LANG"] = "en_US.UTF-8"
        env["PYTHONIOENCODING"] = "utf-8"
        env["DTSS_NO_HOST_AUDIO"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT)

        if norm_sys == "dtss":
            cmd = [
                sys.executable,
                "-u",
                str(REPO_ROOT / "dtss.py"),
                "--data-dir",
                str(self.data_dir),
                "--baud",
                "0",
            ]
            if auto_demo:
                cmd.append("--demo")
        else:
            disk_path = self.data_dir / "ge265_dsu204.json"
            cmd = [
                sys.executable,
                "-u",
                str(REPO_ROOT / "ge265.py"),
                "--baud",
                "0",
                "--disk",
                str(disk_path),
            ]

        use_pty = HAS_POSIX_PTY and os.name != "nt" and not self.force_pipe

        with self._lock:
            self.system = norm_sys
            self.auto_demo = auto_demo
            self._pipe_line_buf = ""
            self._line_scan_buf = ""
            self._replay_chunks.clear()
            self._replay_size = 0

            if use_pty:
                master_fd, slave_fd = pty.openpty()
                self._set_winsize(master_fd, cols=80, rows=24)
                try:
                    proc = subprocess.Popen(
                        cmd,
                        cwd=str(REPO_ROOT),
                        env=env,
                        stdin=slave_fd,
                        stdout=slave_fd,
                        stderr=slave_fd,
                        close_fds=True,
                        start_new_session=True,
                    )
                finally:
                    os.close(slave_fd)
                self._master_fd = master_fd
                self._using_pty = True
                stream_fd = master_fd
            else:
                popen_kwargs: Dict[str, Any] = {}
                if os.name == "nt":
                    popen_kwargs["creationflags"] = getattr(
                        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
                    )
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(REPO_ROOT),
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    bufsize=0,
                    **popen_kwargs,
                )
                self._master_fd = None
                self._using_pty = False
                stream_fd = proc.stdout.fileno() if proc.stdout is not None else -1

            self._proc = proc
            self.running = True
            self.last_status = (
                "CONNECTED TO KIEWIT DTSS"
                if norm_sys == "dtss"
                else "GE-265 ONLINE"
            )

        status = self.status_dict()
        self._broadcast({"type": "status", **status})

        stop_ev = threading.Event()
        self._reader_stop = stop_ev
        self._reader_thread = threading.Thread(
            target=self._reader_loop,
            args=(proc, stream_fd, use_pty, stop_ev),
            daemon=True,
        )
        self._reader_thread.start()
        return status

    def stop(self) -> None:
        with self._lock:
            proc = self._proc
            master_fd = self._master_fd
            stop_ev = self._reader_stop
            reader_thread = self._reader_thread
            self._proc = None
            self._master_fd = None
            self._reader_stop = None
            self._reader_thread = None
            self.running = False
            self._pipe_line_buf = ""

        if stop_ev is not None:
            stop_ev.set()

        if proc is not None:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            if proc.poll() is None:
                try:
                    if hasattr(os, "killpg") and os.name != "nt":
                        os.killpg(proc.pid, signal.SIGHUP)
                    else:
                        proc.terminate()
                    proc.wait(timeout=0.5)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=0.5)
                    except Exception:
                        pass

        if reader_thread is not None and reader_thread.is_alive():
            reader_thread.join(timeout=0.8)

        if master_fd is not None:
            try:
                os.close(master_fd)
            except OSError:
                pass

        if proc is not None and proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass

        self.last_status = "DISCONNECTED"
        self._broadcast({"type": "status", **self.status_dict()})

    def resize(self, cols: int, rows: int = 24) -> None:
        with self._lock:
            fd = self._master_fd
            using_pty = self._using_pty
        if using_pty and fd is not None:
            self._set_winsize(fd, cols=max(40, cols), rows=max(12, rows))

    def send_input(self, text: str) -> None:
        if not text:
            return
        with self._lock:
            proc = self._proc
            fd = self._master_fd
            using_pty = self._using_pty
            running = self.running

        if not running or proc is None:
            return

        if using_pty and fd is not None:
            try:
                os.write(fd, text.encode("utf-8", errors="ignore"))
            except OSError:
                pass
            return

        # Pipe mode (Windows / --pipe): provide local line buffering + echo
        if proc.stdin is None:
            return
        echo_chunks: List[str] = []
        flush_lines: List[bytes] = []
        with self._lock:
            for ch in text:
                if ch in ("\r", "\n"):
                    echo_chunks.append("\r\n")
                    line_payload = (self._pipe_line_buf + "\n").encode("utf-8", errors="ignore")
                    flush_lines.append(line_payload)
                    self._pipe_line_buf = ""
                elif ch in ("\x7f", "\x08"):
                    if self._pipe_line_buf:
                        self._pipe_line_buf = self._pipe_line_buf[:-1]
                        echo_chunks.append("\x08 \x08")
                elif ch == "\x15":  # Ctrl-U
                    n = len(self._pipe_line_buf)
                    if n:
                        echo_chunks.append("\x08 \x08" * n)
                        self._pipe_line_buf = ""
                elif ord(ch) >= 0x20 or ch == "\t":
                    self._pipe_line_buf += ch
                    echo_chunks.append(ch)

        if echo_chunks:
            self._emit_output("".join(echo_chunks))

        for payload in flush_lines:
            try:
                proc.stdin.write(payload)
                proc.stdin.flush()
            except OSError:
                break

    def send_break(self) -> None:
        with self._lock:
            proc = self._proc
            fd = self._master_fd
            using_pty = self._using_pty
            running = self.running
        if not running or proc is None:
            return

        if using_pty and fd is not None:
            try:
                os.write(fd, b"\x03")
            except OSError:
                pass
        else:
            try:
                if os.name == "nt":
                    ctrl_break = getattr(signal, "CTRL_BREAK_EVENT", None)
                    if ctrl_break is not None:
                        proc.send_signal(ctrl_break)
                else:
                    proc.send_signal(signal.SIGINT)
            except Exception:
                pass

    def send_eof(self) -> None:
        with self._lock:
            proc = self._proc
            fd = self._master_fd
            using_pty = self._using_pty
            running = self.running
        if not running or proc is None:
            return

        if using_pty and fd is not None:
            try:
                os.write(fd, b"\x04")
            except OSError:
                pass
        elif proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass

    def _set_winsize(self, fd: int, *, cols: int, rows: int) -> None:
        if not HAS_POSIX_PTY or fcntl is None or struct is None or termios is None:
            return
        try:
            winsize = struct.pack("HHHH", rows, cols, 0, 0)
            fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
        except OSError:
            pass

    def _reader_loop(
        self,
        proc: subprocess.Popen[bytes],
        fd: int,
        using_pty: bool,
        stop_ev: threading.Event,
    ) -> None:
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        try:
            while not stop_ev.is_set():
                chunk = b""
                if using_pty:
                    try:
                        rlist, _, _ = select.select([fd], [], [], 0.1)
                    except (OSError, ValueError):
                        break
                    if not rlist:
                        if proc.poll() is not None:
                            break
                        continue
                    try:
                        chunk = os.read(fd, 4096)
                    except (OSError, ValueError):
                        break
                else:
                    if proc.stdout is None:
                        break
                    try:
                        chunk = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(1)
                    except (OSError, ValueError):
                        break
                if not chunk:
                    break
                text = decoder.decode(chunk)
                if text:
                    self._handle_output_text(text)
            tail = decoder.decode(b"", final=True)
            if tail:
                self._handle_output_text(tail)
        finally:
            should_emit = False
            with self._lock:
                if self._proc is proc:
                    self.running = False
                    self.last_status = "DISCONNECTED (PRESS RESET)"
                    should_emit = True
            if should_emit:
                self._broadcast({"type": "status", **self.status_dict()})

    def _handle_output_text(self, text: str) -> None:
        self._emit_output(text)
        with self._lock:
            self._line_scan_buf += text
            lines = self._line_scan_buf.splitlines(keepends=True)
            if lines and not lines[-1].endswith(("\n", "\r")):
                self._line_scan_buf = lines.pop()
            else:
                self._line_scan_buf = ""

        for ln in lines:
            m = AUDIO_PLAY_RE.search(ln)
            if m:
                wav_path = Path(m.group(1).strip())
                fname = wav_path.name
                if SAFE_WAV_NAME_RE.match(fname):
                    self._broadcast({
                        "type": "audio",
                        "url": f"/api/audio/{fname}",
                        "filename": fname,
                    })

    def _emit_output(self, text: str) -> None:
        ev = {"type": "output", "text": text}
        with self._lock:
            self._replay_chunks.append(text)
            self._replay_size += len(text)
            while self._replay_size > 65536 and self._replay_chunks:
                dropped = self._replay_chunks.pop(0)
                self._replay_size -= len(dropped)
            subs = list(self._subscribers)
        for q in subs:
            q.put(ev)

    def _broadcast(self, event: Dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            q.put(event)


class DTSSAppServer(ThreadingHTTPServer):
    """Localhost HTTP + SSE server backing the cross-platform CRT/Teletype UI."""

    daemon_threads = True
    block_on_close = False
    allow_reuse_address = True

    def __init__(
        self,
        bridge: EmulatorBridge,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> None:
        self.bridge = bridge
        super().__init__((host, port), _DTSSRequestHandler)

    def shutdown_cleanly(self) -> None:
        self.bridge.close_all_subscribers()
        self.bridge.stop()
        self.shutdown()
        self.server_close()

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc_type = sys.exc_info()[0]
        if exc_type is not None and issubclass(exc_type, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class _DTSSRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    @property
    def bridge(self) -> EmulatorBridge:
        return self.server.bridge  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep terminal output quiet

    def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 1_048_576:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            html = UI_HTML_PATH.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/status":
            self._send_json(self.bridge.status_dict())
            return

        if path == "/api/stream":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            q, replay = self.bridge.subscribe_with_replay()
            try:
                init_ev = {"type": "status", **self.bridge.status_dict()}
                self.wfile.write(f"data: {json.dumps(init_ev)}\n\n".encode("utf-8"))
                if replay:
                    replay_ev = {"type": "output", "text": replay}
                    self.wfile.write(f"data: {json.dumps(replay_ev)}\n\n".encode("utf-8"))
                self.wfile.flush()

                while True:
                    try:
                        ev = q.get(timeout=15.0)
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        continue
                    if ev is None:
                        break
                    self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                self.bridge.unsubscribe(q)
            return

        if path.startswith("/api/audio/"):
            raw_name = unquote(path[len("/api/audio/"):])
            if not SAFE_WAV_NAME_RE.match(raw_name):
                self._send_json({"error": "invalid audio filename"}, status=HTTPStatus.BAD_REQUEST)
                return
            wav_file = (self.bridge.audio_dir / raw_name).resolve()
            try:
                wav_file.relative_to(self.bridge.audio_dir.resolve())
            except ValueError:
                self._send_json({"error": "forbidden"}, status=HTTPStatus.FORBIDDEN)
                return
            if not wav_file.is_file():
                self._send_json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)
                return
            data = wav_file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(data)
            return

        self._send_json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception:
            self._send_json({"error": "invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/input":
            text = str(body.get("text", ""))
            self.bridge.send_input(text)
            self._send_json({"ok": True})
            return

        if path == "/api/start":
            system = str(body.get("system", "dtss"))
            auto_demo = bool(body.get("auto_demo", True))
            status = self.bridge.start(system=system, auto_demo=auto_demo)
            self._send_json(status)
            return

        if path == "/api/break":
            self.bridge.send_break()
            self._send_json({"ok": True})
            return

        if path == "/api/eof":
            self.bridge.send_eof()
            self._send_json({"ok": True})
            return

        if path == "/api/resize":
            cols = int(body.get("cols", 80))
            rows = int(body.get("rows", 24))
            self.bridge.resize(cols=cols, rows=rows)
            self._send_json({"ok": True})
            return

        self._send_json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)


def _find_app_mode_browser() -> Optional[str]:
    """Locate a Chromium/Edge binary capable of --app= chromeless desktop windows."""
    candidates: List[str] = []
    if sys.platform.startswith("win"):
        program_files = [
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("LocalAppData", ""),
        ]
        for base in program_files:
            if not base:
                continue
            candidates.extend([
                os.path.join(base, r"Microsoft\Edge\Application\msedge.exe"),
                os.path.join(base, r"Google\Chrome\Application\chrome.exe"),
                os.path.join(base, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
            ])
        for exe in ("msedge.exe", "chrome.exe", "brave.exe"):
            found = shutil.which(exe)
            if found:
                candidates.append(found)
    elif sys.platform == "darwin":
        candidates.extend([
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        ])
    else:
        for exe in (
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "microsoft-edge",
            "microsoft-edge-stable",
            "brave-browser",
        ):
            found = shutil.which(exe)
            if found:
                candidates.append(found)

    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def open_app_window(url: str) -> bool:
    """Open the CRT/Teletype UI in a standalone browser app window (or default browser)."""
    browser_bin = _find_app_mode_browser()
    if browser_bin:
        try:
            subprocess.Popen(
                [
                    browser_bin,
                    f"--app={url}",
                    "--window-size=1120,780",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            pass
    return webbrowser.open(url)
