"""Tests for server.py (routes and files) and the page files in static/.

Every expected result comes from REQUIREMENTS.md. The route names, the
handle_request function and the file layout come from PLAN.md. Tests call
handle_request directly, so no network is used.

Run from maze-starter/:  python3 -m unittest discover -s tests -v
"""

import json
import os
import re
import sys
import unittest
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urljoin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import maze  # noqa: E402
import server  # noqa: E402

INDEX_HTML = os.path.join(ROOT, "static", "index.html")
STYLE_CSS = os.path.join(ROOT, "static", "style.css")
GAME_JS = os.path.join(ROOT, "static", "game.js")
FONT = os.path.join(ROOT, "fonts", "PressStart2P-Regular.ttf")
FONT_URL = "/fonts/PressStart2P-Regular.ttf"

# Row 16: the palette.
PALETTE = {
    "#0b0b14",  # page background
    "#14142b",  # passage
    "#3b5dc9",  # wall
    "#29366f",  # wall shading
    "#ffcd75",  # player
    "#38b764",  # exit
    "#f8f8f8",  # text
}

ARROWS = {
    "ArrowUp": (-1, 0),
    "ArrowDown": (1, 0),
    "ArrowLeft": (0, -1),
    "ArrowRight": (0, 1),
}


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def find_path(grid):
    """Breadth-first search written in this test: arrow keys from (0, 0) to (14, 14)."""
    start, goal = (0, 0), (14, 14)
    came_from = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell == goal:
            keys = []
            while came_from[cell] is not None:
                cell, key = came_from[cell]
                keys.append(key)
            return keys[::-1]
        for key, (dr, dc) in ARROWS.items():
            r, c = cell[0] + dr, cell[1] + dc
            if 0 <= r < 15 and 0 <= c < 15 and grid[r][c] == "." and (r, c) not in came_from:
                came_from[(r, c)] = (cell, key)
                queue.append((r, c))
    raise AssertionError("no path from start to exit")


def call(store, method, path, body=b"", now=0.0):
    """Call the server and return (status, headers with lower-case names, body)."""
    status, headers, data = server.handle_request(store, method, path, body, now)
    return status, {name.lower(): value for name, value in headers.items()}, data


def post_json(store, path, obj, now=0.0):
    return call(store, "POST", path, json.dumps(obj).encode("utf-8"), now)


def as_json(data):
    return json.loads(data.decode("utf-8"))


class ServesFiles(unittest.TestCase):
    """The page, its CSS and JS, and the font are served (rows 14, 15).
    PLAN: only the files listed are served; any other path is 404."""

    def setUp(self):
        self.store = maze.GameStore()

    def test_index_page(self):
        status, headers, data = call(self.store, "GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(data, read_bytes(INDEX_HTML))
        self.assertIn("text/html", headers.get("content-type", ""))

    def test_style_css(self):
        status, headers, data = call(self.store, "GET", "/static/style.css")
        self.assertEqual(status, 200)
        self.assertEqual(data, read_bytes(STYLE_CSS))
        self.assertIn("text/css", headers.get("content-type", ""))

    def test_game_js(self):
        status, headers, data = call(self.store, "GET", "/static/game.js")
        self.assertEqual(status, 200)
        self.assertEqual(data, read_bytes(GAME_JS))
        self.assertIn("javascript", headers.get("content-type", ""))

    def test_font_file(self):
        """Row 15: the font comes with this folder and is served from it."""
        status, _, data = call(self.store, "GET", FONT_URL)
        self.assertEqual(status, 200)
        self.assertEqual(data, read_bytes(FONT))

    def test_other_paths_are_not_found(self):
        for path in [
            "/nope",
            "/maze.py",
            "/server.py",
            "/REQUIREMENTS.md",
            "/PLAN.md",
            "/static/nope.js",
            "/static/../maze.py",
            "/static/%2e%2e/maze.py",
            "/fonts/../server.py",
            "/fonts/OFL.txt",
            "/tests/test_maze.py",
            "/api/nope",
        ]:
            with self.subTest(path=path):
                status, _, _ = call(self.store, "GET", path)
                self.assertEqual(status, 404)


class NewMazeApi(unittest.TestCase):
    """Rows 9 and 10: "New maze" uses a new seed; a typed seed makes its maze."""

    def setUp(self):
        self.store = maze.GameStore()

    def test_new_maze_without_a_seed(self):
        seeds = []
        for _ in range(2):
            status, headers, data = post_json(self.store, "/api/new", {})
            self.assertEqual(status, 200)
            self.assertIn("application/json", headers.get("content-type", ""))
            state = as_json(data)
            self.assertIsInstance(state["game_id"], str)
            self.assertIsInstance(state["seed"], int)
            self.assertEqual(state["grid"], maze.generate_maze(state["seed"]))
            self.assertEqual(state["player"], [0, 0])
            self.assertEqual(state["exit"], [14, 14])
            self.assertIs(state["complete"], False)
            self.assertIs(state["running"], False)
            self.assertEqual(state["elapsed"], 0)
            seeds.append(state["seed"])
        self.assertNotEqual(seeds[0], seeds[1])

    def test_new_maze_from_a_typed_seed(self):
        status, _, data = post_json(self.store, "/api/new", {"seed": "12345"})
        self.assertEqual(status, 200)
        state = as_json(data)
        self.assertEqual(state["seed"], 12345)
        self.assertEqual(state["grid"], maze.generate_maze(12345))
        self.assertEqual(state["player"], [0, 0])

    def test_same_typed_seed_gives_same_maze(self):
        _, _, first = post_json(self.store, "/api/new", {"seed": "777"})
        _, _, second = post_json(self.store, "/api/new", {"seed": " 777 "})
        self.assertEqual(as_json(first)["grid"], as_json(second)["grid"])
        self.assertNotEqual(as_json(first)["game_id"], as_json(second)["game_id"])

    def test_bad_seed_is_rejected_with_a_message(self):
        for seed in ["abc", "", "-1", "1.5", "1000000000"]:
            with self.subTest(seed=seed):
                status, _, data = post_json(self.store, "/api/new", {"seed": seed})
                self.assertEqual(status, 400)
                body = as_json(data)
                self.assertIsInstance(body["error"], str)
                self.assertTrue(body["error"].strip())


class PlayApi(unittest.TestCase):
    """Rows 6, 7, 8, 11: key presses, completion, reset and timer through the server."""

    def setUp(self):
        self.store = maze.GameStore()
        _, _, data = post_json(self.store, "/api/new", {"seed": "12345"}, now=0.0)
        self.game_id = as_json(data)["game_id"]
        self.path = find_path(maze.generate_maze(12345))

    def press(self, key, now):
        return post_json(self.store, "/api/press", {"game_id": self.game_id, "key": key}, now)

    def test_press_moves_one_cell(self):
        status, _, data = self.press(self.path[0], 10.0)
        self.assertEqual(status, 200)
        state = as_json(data)
        dr, dc = ARROWS[self.path[0]]
        self.assertEqual(state["player"], [dr, dc])
        self.assertIs(state["running"], True)

    def test_press_off_the_edge_does_not_move(self):
        _, _, data = self.press("ArrowUp", 5.0)
        state = as_json(data)
        self.assertEqual(state["player"], [0, 0])
        self.assertEqual(state["elapsed"], 0)

    def test_r_resets(self):
        self.press(self.path[0], 10.0)
        self.press(self.path[1], 11.0)
        _, _, data = self.press("R", 12.0)
        state = as_json(data)
        self.assertEqual(state["player"], [0, 0])
        self.assertIs(state["complete"], False)

    def test_play_to_the_exit(self):
        self.press(self.path[0], 10.0)
        _, _, data = call(self.store, "GET", f"/api/state?game_id={self.game_id}", now=13.0)
        self.assertAlmostEqual(as_json(data)["elapsed"], 3.0)

        rest = self.path[1:]
        for i, key in enumerate(rest, start=1):
            status, _, data = self.press(key, 10.0 + 10.0 * i / len(rest))
            self.assertEqual(status, 200)
        state = as_json(data)
        self.assertEqual(state["player"], [14, 14])
        self.assertIs(state["complete"], True)

        status, _, data = call(self.store, "GET", f"/api/state?game_id={self.game_id}", now=50.0)
        self.assertEqual(status, 200)
        state = as_json(data)
        self.assertIs(state["complete"], True)
        self.assertIs(state["running"], False)
        self.assertAlmostEqual(state["elapsed"], 10.0)

    def test_state_after_reload(self):
        self.press(self.path[0], 10.0)
        status, headers, data = call(self.store, "GET", f"/api/state?game_id={self.game_id}", now=12.0)
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers.get("content-type", ""))
        state = as_json(data)
        self.assertEqual(state["seed"], 12345)
        self.assertEqual(state["grid"], maze.generate_maze(12345))
        dr, dc = ARROWS[self.path[0]]
        self.assertEqual(state["player"], [dr, dc])
        self.assertAlmostEqual(state["elapsed"], 2.0)

    def test_unknown_game_id_is_not_found(self):
        status, _, _ = post_json(self.store, "/api/press", {"game_id": "nope", "key": "ArrowDown"})
        self.assertEqual(status, 404)
        status, _, _ = call(self.store, "GET", "/api/state?game_id=nope")
        self.assertEqual(status, 404)
        status, _, _ = call(self.store, "GET", "/api/record?game_id=nope")
        self.assertEqual(status, 404)


class RecordApi(unittest.TestCase):
    """Row 12: a link downloads a record of the game as indented JSON."""

    def test_record_download(self):
        store = maze.GameStore()
        _, _, data = post_json(store, "/api/new", {"seed": "12345"}, now=100.0)
        game_id = as_json(data)["game_id"]
        path = find_path(maze.generate_maze(12345))
        keys = ["ArrowUp", path[0], "R"]
        for i, key in enumerate(keys, start=1):
            post_json(store, "/api/press", {"game_id": game_id, "key": key}, now=100.0 + i)

        status, headers, data = call(store, "GET", f"/api/record?game_id={game_id}", now=110.0)
        self.assertEqual(status, 200)
        disposition = headers.get("content-disposition", "")
        self.assertIn("attachment", disposition)
        self.assertIn('filename="maze-12345.json"', disposition)

        text = data.decode("utf-8")
        self.assertIn("\n ", text)
        record = json.loads(text)
        self.assertEqual(record["seed"], 12345)
        self.assertEqual([p["key"] for p in record["presses"]], keys)
        for press, expected in zip(record["presses"], [1.0, 2.0, 3.0]):
            self.assertAlmostEqual(press["time"], expected)
        self.assertEqual(record["result"], {"complete": False, "time": None})


class OneGamePerTab(unittest.TestCase):
    """Row 13: each browser tab has its own game."""

    def test_two_games_are_separate(self):
        store = maze.GameStore()
        _, _, a = post_json(store, "/api/new", {"seed": "12345"}, now=0.0)
        _, _, b = post_json(store, "/api/new", {"seed": "12345"}, now=0.0)
        id_a, id_b = as_json(a)["game_id"], as_json(b)["game_id"]
        self.assertNotEqual(id_a, id_b)

        path = find_path(maze.generate_maze(12345))
        post_json(store, "/api/press", {"game_id": id_a, "key": path[0]}, now=10.0)
        post_json(store, "/api/press", {"game_id": id_a, "key": path[1]}, now=11.0)

        _, _, data = call(store, "GET", f"/api/state?game_id={id_b}", now=15.0)
        state_b = as_json(data)
        self.assertEqual(state_b["player"], [0, 0])
        self.assertEqual(state_b["elapsed"], 0)
        _, _, data = call(store, "GET", f"/api/record?game_id={id_b}", now=15.0)
        self.assertEqual(json.loads(data)["presses"], [])

        _, _, data = call(store, "GET", f"/api/state?game_id={id_a}", now=15.0)
        self.assertNotEqual(as_json(data)["player"], [0, 0])


class PageParser(HTMLParser):
    """Collects the tags of index.html and the text inside each button."""

    def __init__(self):
        super().__init__()
        self.tags = []          # (tag, attrs dict)
        self.buttons = []       # text of each <button>
        self._button_text = None

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "button":
            self._button_text = ""

    def handle_endtag(self, tag):
        if tag == "button" and self._button_text is not None:
            self.buttons.append(" ".join(self._button_text.split()))
            self._button_text = None

    def handle_data(self, data):
        if self._button_text is not None:
            self._button_text += data


def parse_page():
    parser = PageParser()
    parser.feed(read_text(INDEX_HTML))
    return parser


def css_rules(css):
    """Split CSS into (selector, {property: value}) pairs. Comments are removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = []
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        decls = {}
        for part in body.split(";"):
            if ":" in part:
                name, value = part.split(":", 1)
                decls[name.strip().lower()] = value.strip()
        rules.append((selector.strip(), decls))
    return rules


def selector_matches(selector, element):
    """True if one part of a selector list targets the element (or everything)."""
    for part in selector.split(","):
        part = part.strip()
        if part == "*" or re.match(rf"^{re.escape(element)}(?![\w-])", part):
            return True
    return False


class PageLayout(unittest.TestCase):
    """Rows 9-12 and 14: the page has the parts the requirements name."""

    def test_page_loads_its_css_and_js(self):
        page = parse_page()
        links = [a.get("href", "") for t, a in page.tags if t == "link"]
        scripts = [a.get("src", "") for t, a in page.tags if t == "script"]
        self.assertTrue(any(urljoin("/", h) == "/static/style.css" for h in links), links)
        self.assertTrue(any(urljoin("/", s) == "/static/game.js" for s in scripts), scripts)

    def test_canvas_is_15_tiles_of_8_pixels(self):
        """Row 14: 15 cells x 8 pixels = 120 pixels each way."""
        page = parse_page()
        canvases = [a for t, a in page.tags if t == "canvas"]
        self.assertEqual(len(canvases), 1)
        self.assertEqual(canvases[0].get("width"), "120")
        self.assertEqual(canvases[0].get("height"), "120")

    def test_buttons_and_seed_field(self):
        """Rows 9 and 10: "New maze" and "Enter" buttons, and a seed field."""
        page = parse_page()
        self.assertIn("New maze", page.buttons)
        self.assertIn("Enter", page.buttons)
        self.assertTrue(any(t == "input" for t, _ in page.tags))

    def test_download_link(self):
        """Row 12: the page has a link."""
        page = parse_page()
        self.assertTrue(any(t == "a" for t, _ in page.tags))


class Look(unittest.TestCase):
    """Rows 14, 15, 16: pixel art, the font file, and the palette."""

    def test_canvas_is_pixelated(self):
        """Row 14: the canvas is scaled up without blurring."""
        page = parse_page()
        canvas = next(a for t, a in page.tags if t == "canvas")
        names = ["canvas"]
        if canvas.get("id"):
            names.append("#" + canvas["id"])
        found = False
        for selector, decls in css_rules(read_text(STYLE_CSS)):
            if any(selector_matches(selector, name) for name in names):
                if decls.get("image-rendering", "").lower() == "pixelated":
                    found = True
        self.assertTrue(found, "no canvas rule with image-rendering: pixelated")

    def _font_family(self):
        for selector, decls in css_rules(read_text(STYLE_CSS)):
            if selector.lower() == "@font-face":
                src = decls.get("src", "")
                url = re.search(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", src)
                if url and urljoin("/static/style.css", url.group(1)) == FONT_URL:
                    return decls.get("font-family", "").strip("'\" ")
        return None

    def test_font_face_points_to_the_font_file(self):
        """Row 15: @font-face loads fonts/PressStart2P-Regular.ttf from this folder."""
        family = self._font_family()
        self.assertTrue(family, "no @font-face whose url() leads to " + FONT_URL)

    def test_body_buttons_and_inputs_use_the_font(self):
        """Row 15: all text uses the font, including buttons and the seed field."""
        family = self._font_family()
        self.assertTrue(family)
        rules = css_rules(read_text(STYLE_CSS))
        for element in ["body", "button", "input"]:
            with self.subTest(element=element):
                ok = False
                for selector, decls in rules:
                    if not selector_matches(selector, element):
                        continue
                    value = decls.get("font-family", "") + " " + decls.get("font", "")
                    if family in value:
                        ok = True
                    elif element != "body" and re.search(r"\binherit\b", value):
                        ok = True
                self.assertTrue(ok, f"{element} does not use {family}")

    def test_palette(self):
        """Row 16: every palette colour is used, and no other hex colour is."""
        text = read_text(STYLE_CSS) + "\n" + read_text(GAME_JS)
        found = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", text)}
        self.assertEqual(PALETTE - found, set(), "palette colours not used")
        self.assertEqual(found - PALETTE, set(), "colours not in the palette")


class ServerStarts(unittest.TestCase):
    """Requirements: `python3 server.py` starts the game (PLAN: main(port=8000))."""

    def test_main_exists(self):
        self.assertTrue(callable(server.main))
        self.assertIn("__main__", read_text(os.path.join(ROOT, "server.py")))


if __name__ == "__main__":
    unittest.main()
