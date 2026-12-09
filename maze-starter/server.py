"""Small web server for the maze game. Run `python3 server.py` and open the URL it prints.

All game rules live in maze.py. This file only routes requests. The
handle_request function does the routing without any network, so tests can
call it directly.
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import maze

ROOT = os.path.dirname(os.path.abspath(__file__))

# Only these files are served. Any other path is 404.
FILES = {
    "/": ("static/index.html", "text/html; charset=utf-8"),
    "/static/style.css": ("static/style.css", "text/css; charset=utf-8"),
    "/static/game.js": ("static/game.js", "text/javascript; charset=utf-8"),
    "/fonts/PressStart2P-Regular.ttf": ("fonts/PressStart2P-Regular.ttf", "font/ttf"),
}


def json_response(status, obj, extra_headers=None):
    headers = {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"}
    if extra_headers:
        headers.update(extra_headers)
    return status, headers, json.dumps(obj).encode("utf-8")


def error(status, message):
    return json_response(status, {"error": message})


def read_json(body):
    """Parse a request body as a JSON object, or return None if it is not one."""
    try:
        data = json.loads(body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def handle_request(store, method, path, body, now):
    """Route one request. Returns (status, headers, body bytes)."""
    parts = urlsplit(path)
    route = parts.path
    query = parse_qs(parts.query)

    if method == "GET" and route in FILES:
        rel, content_type = FILES[route]
        with open(os.path.join(ROOT, rel), "rb") as f:
            data = f.read()
        return 200, {"Content-Type": content_type}, data

    if method == "POST" and route == "/api/new":
        data = read_json(body)
        if data is None:
            return error(400, "The request was not valid JSON.")
        seed = data.get("seed")
        if seed is not None:
            if isinstance(seed, bool) or not isinstance(seed, (str, int)):
                return error(400, "The seed must be a whole number from 0 to 999999999.")
            try:
                seed = maze.parse_seed(str(seed))
            except ValueError as exc:
                return error(400, str(exc))
        game_id = store.new_game(seed, now)
        state = store.get(game_id).state(now)
        return json_response(200, {"game_id": game_id, **state})

    if method == "POST" and route == "/api/press":
        data = read_json(body)
        if data is None:
            return error(400, "The request was not valid JSON.")
        try:
            game = store.get(str(data.get("game_id")))
        except KeyError:
            return error(404, "Unknown game.")
        game.press(str(data.get("key", "")), now)
        return json_response(200, game.state(now))

    if method == "GET" and route in ("/api/state", "/api/record"):
        game_id = query.get("game_id", [""])[0]
        try:
            game = store.get(game_id)
        except KeyError:
            return error(404, "Unknown game.")
        if route == "/api/state":
            return json_response(200, game.state(now))
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Content-Disposition": f'attachment; filename="maze-{game.seed}.json"',
            "Cache-Control": "no-store",
        }
        return 200, headers, game.record_json().encode("utf-8")

    return error(404, "Not found.")


def make_handler(store):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _respond(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            with lock:
                status, headers, data = handle_request(store, method, self.path, body, time.time())
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._respond("GET")

        def do_POST(self):
            self._respond("POST")

        def log_message(self, format, *args):
            pass  # keep the terminal quiet

    return Handler


def main(port=8000):
    store = maze.GameStore()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store))
    print(f"Maze game running at http://localhost:{port}  (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
