"""Local DeepSeek / ChatGPT → Open WebUI converter with a browser-based interface."""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from converter import (
    MAX_UPLOAD_BYTES,
    catalog_summaries,
    ConversionError,
    export_chats,
    load_chat_catalog,
    summarize_chat,
)


WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_FILES = {"/": "index.html", "/index.html": "index.html",
                "/styles.css": "styles.css", "/app.js": "app.js"}


class ConverterServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int]):
        super().__init__(address, ConverterHandler)
        self.chats = []
        self.lock = threading.RLock()


class ConverterHandler(BaseHTTPRequestHandler):
    server: ConverterServer

    def log_message(self, format: str, *args: object) -> None:
        # Do not log potentially sensitive URLs, query strings, or message content.
        return

    def _headers(self, status: HTTPStatus, content_type: str, length: int,
                 download: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="openwebui-import.json"')
        self.end_headers()

    def _send(self, data: bytes, status: HTTPStatus = HTTPStatus.OK,
              content_type: str = "application/json; charset=utf-8", download: bool = False) -> None:
        self._headers(status, content_type, len(data), download)
        self.wfile.write(data)

    def _json(self, data: object, status: HTTPStatus = HTTPStatus.OK,
              download: bool = False) -> None:
        self._send(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                   status, "application/json; charset=utf-8", download)

    def _error(self, status: HTTPStatus, message: str) -> None:
        self._json({"error": message}, status)

    def _local_request(self) -> bool:
        host = self.headers.get("Host", "")
        return host in {f"127.0.0.1:{self.server.server_port}",
                        f"localhost:{self.server.server_port}"}

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True  # CLI clients have no Origin; localhost remains the only bind.
        return origin in {f"http://127.0.0.1:{self.server.server_port}",
                          f"http://localhost:{self.server.server_port}"}

    def do_GET(self) -> None:
        if not self._local_request():
            return self._error(HTTPStatus.FORBIDDEN, "Only localhost is allowed.")
        path = urlsplit(self.path).path
        if path in STATIC_FILES:
            file = WEB_DIR / STATIC_FILES[path]
            payload = file.read_bytes()
            return self._send(payload, content_type=mimetypes.guess_type(file.name)[0] or "text/plain")
        if path == "/api/chats":
            with self.server.lock:
                return self._json({"chats": catalog_summaries(self.server.chats)})
        if path == "/api/preview":
            query = parse_qs(urlsplit(self.path).query)
            try:
                index = int(query["index"][0])
                leaf = query.get("leaf", [None])[0]
                with self.server.lock:
                    if not 0 <= index < len(self.server.chats):
                        raise ConversionError("Invalid chat index.")
                    chat = self.server.chats[index]
                    if leaf and leaf not in chat.messages:
                        raise ConversionError("Selected branch not found.")
                    path_messages = chat.path(leaf)
                preview = [{"role": m.role, "content": m.content[:15000],
                            "thinking": m.thinking[:5000], "timestamp": m.timestamp,
                            "model": m.model, "source_id": m.source_id}
                           for m in path_messages[-180:]]
                return self._json({"title": chat.title, "messages": preview,
                                   "total": len(path_messages), "truncated": len(path_messages) > 180,
                                   "chat": summarize_chat(chat, index)})
            except ConversionError as exc:
                return self._error(HTTPStatus.BAD_REQUEST, str(exc))
            except (ValueError, KeyError, IndexError):
                return self._error(HTTPStatus.BAD_REQUEST, "Invalid chat or branch.")
        self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def do_POST(self) -> None:
        if not self._local_request() or not self._same_origin():
            return self._error(HTTPStatus.FORBIDDEN, "Only same-origin localhost requests are allowed.")
        path = urlsplit(self.path).path
        if path not in {"/api/load", "/api/export"}:
            return self._error(HTTPStatus.NOT_FOUND, "Not found.")
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        max_length = MAX_UPLOAD_BYTES if path == "/api/load" else 512 * 1024
        if length < 0 or length > max_length:
            return self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Invalid upload size.")
        payload = self.rfile.read(length)
        try:
            if path == "/api/load":
                chats = load_chat_catalog(payload)
                with self.server.lock:
                    self.server.chats = chats
                return self._json({"chats": catalog_summaries(chats)})
            options = json.loads(payload)
            if not isinstance(options, dict):
                raise ConversionError("Invalid export options.")
            indices = options.get("indices")
            branches = options.get("branches", {})
            if not isinstance(indices, list) or not isinstance(branches, dict):
                raise ConversionError("Invalid chat or branch selection.")
            model = options.get("model_override", "")
            if not isinstance(model, str) or len(model) > 100:
                raise ConversionError("Invalid model name.")
            with self.server.lock:
                result = export_chats(self.server.chats, indices, branches=branches,
                                      include_thinking=options.get("include_thinking") is not False,
                                      include_sources=options.get("include_sources") is not False,
                                      model_override=model)
            return self._json(result, download=True)
        except (ConversionError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert DeepSeek and ChatGPT exports or select native Open WebUI chats to Open WebUI chats.")
    parser.add_argument("--input", type=Path, help="Convert a JSON/NDJSON/ZIP export from the command line.")
    parser.add_argument("--output", type=Path, help="Output JSON path for --input.")
    parser.add_argument("--list", action="store_true", help="List chat indices and titles without converting.")
    parser.add_argument("--indices", help="0-based chat indices separated by commas (default: all).")
    parser.add_argument("--no-thinking", action="store_true", help="Omit reasoning blocks.")
    parser.add_argument("--no-sources", action="store_true", help="Omit web search references.")
    parser.add_argument("--model", default="", help="Override model name in all imported messages.")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP port (default: an available port).")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser automatically.")
    args = parser.parse_args()

    if args.input:
        if not args.output and not args.list:
            parser.error("--output or --list is required with --input")
        if args.input.stat().st_size > MAX_UPLOAD_BYTES:
            parser.error("Input exceeds 512 MiB")
        try:
            chats = load_chat_catalog(args.input.read_bytes())
        except (OSError, ConversionError) as exc:
            parser.error(str(exc))
        if args.list:
            for chat in catalog_summaries(chats):
                print(f'{chat["index"]}: {chat["title"]}')
            return
        try:
            indices = [int(value) for value in args.indices.split(",")] if args.indices else list(range(len(chats)))
        except ValueError:
            parser.error("--indices must be comma-separated integers")
        result = export_chats(chats, indices, include_thinking=not args.no_thinking,
                              include_sources=not args.no_sources, model_override=args.model)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Exported {len(result)} chats to {args.output}")
        return
    if args.output or args.indices or args.list:
        parser.error("--output, --indices and --list require --input")
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    with ConverterServer(("127.0.0.1", args.port)) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"DeepSeek / ChatGPT → Open WebUI converter: {url}")
        print("Local-only: no chats are uploaded to an external service. Ctrl+C to stop.")
        if not args.no_browser:
            threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
