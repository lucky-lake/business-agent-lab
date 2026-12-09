# Maze game: first build plan

## Context

`maze-starter/` holds `REQUIREMENTS.md` (16 numbered rows), the font `fonts/PressStart2P-Regular.ttf`, and three prompts: plan (this step), tests, build. This plan is the shared reference for the next two steps. The tests are written from it and from `REQUIREMENTS.md`, and the game is built to pass them. All game rules live in Python so that `unittest` can check them. The browser only draws the maze and sends key presses to the Python server. Only the Python standard library is used, so nothing has to be installed.

On approval, this plan is saved as `maze-starter/PLAN.md` and work stops there.

## Decisions the requirements leave open

- **Grid format.** A maze is a list of 15 strings of 15 characters each: `#` is a wall and `.` is a passage. A position is `(row, col)`, so the start is `(0, 0)` and the exit is `(14, 14)`.
- **Seed.** A whole number from 0 to 999999999. A seed field that is empty or holds anything else is rejected with a message, and the current maze stays.
- **Moves.** A move into a wall or off the edge leaves the player where they are, but the key press is still recorded.
- **Timer start.** The timer starts at the first arrow key press that actually moves the player.
- **After the exit.** Once the game is complete, arrow keys and R do nothing. A new game starts with "New maze" or a seed.
- **R mid-game.** R sends the player back to the start. The timer keeps running.
- **Times.** Every function that needs the time takes it as a `now` argument in seconds, so tests can pass exact numbers. Times in the record are seconds since the maze was made, rounded to 3 decimals.
- **Typing in the seed field.** While the seed field has focus, arrow keys and R are not sent to the game.
- **Per-tab games.** The server keeps many games, each under its own id. Each tab keeps its game id in `sessionStorage`, which is separate for every tab, so tabs never share a game.

## Part 1: Acceptance criteria (one per row)

"Test" means `unittest` can check it. "Person" means someone checks it in the browser after running `python3 server.py`.

1. **15×15.** Test: for seeds 0–199, `generate_maze(seed)` returns 15 strings, each 15 characters long, using only `#` and `.`.
2. **Start/exit.** Test: for seeds 0–199, `grid[0][0]` and `grid[14][14]` are `.`. A new `Game` has `player == (0, 0)`, and its state shows `exit == (14, 14)`.
3. **Path exists.** Test: for seeds 0–199, a breadth-first search written in the test (moving up, down, left and right through `.` cells) reaches `(14, 14)` from `(0, 0)`.
4. **Same seed, same maze.** Test: for seeds 0–199, two calls to `generate_maze(seed)` return equal grids. A maze made in a separate `python3` process for seed 42 equals the one made in the test process. Seeds 0–9 give at least 2 different mazes.
5. **≥30% walls.** Test: for seeds 0–199, the grid has at least 68 `#` cells (30% of 225 is 67.5).
6. **One cell per arrow.** Test: from a passage cell, each of `ArrowUp/Down/Left/Right` changes `player` by exactly 1 in that direction when the target is `.`. If the target is `#` or off the grid, `player` is unchanged. Person: each arrow press moves the sprite one tile, and the page does not scroll.
7. **Complete at exit.** Test: following a path to `(14, 14)` (found by the test's own search) sets `complete` to `True` on the last move and not before. Later arrow keys do not move the player. Person: reaching the exit shows a "Complete" message.
8. **R resets.** Test: after some moves, `press("r")` and `press("R")` each set `player` back to `(0, 0)`. `complete` stays `False`.
9. **New maze.** Test: two `POST /api/new` requests with no seed return different seeds, and each grid equals `generate_maze` of its seed. Person: clicking "New maze" changes the seed shown in the field and the maze.
10. **Seed field.** Test: `POST /api/new` with seed `"12345"` returns seed 12345 and a grid equal to `generate_maze(12345)`. Seed `"abc"` returns status 400 with an error. `parse_seed` accepts `"0"` and `"999999999"` and rejects `""`, `"-1"`, `"1.5"`, `"abc"` and `"1000000000"`. Person: typing 12345 and pressing Enter gives the same maze as typing 12345 and clicking "Enter".
11. **Timer.** Test: `elapsed(now)` is 0 before any move and stays 0 after a move into a wall. The first real move happens at t=10. At t=13, `elapsed` is 3. The exit is reached at t=20, and at t=50 `elapsed` is still 10. Person: the timer shows 0 until the first move, counts up, and stops at the exit.
12. **Record download.** Test: `record_json()` parses as JSON, contains a newline followed by an indent, and has the keys `seed`, `presses` and `result`. `presses` has one `{"key", "time"}` entry for every accepted key press, including wall bumps and R. `result` has `complete` (true/false) and `time` (seconds, or null). `GET /api/record?game_id=…` sends this JSON with `Content-Disposition: attachment`. Person: clicking the link saves a `.json` file.
13. **One game per tab.** Test: a `GameStore` with two games. A key press in one does not change the other's player, presses or timer. Person: in two tabs, moving in one tab and reloading the other shows that the other tab's player has not moved.
14. **Pixel art, 8×8 tiles.** Test: `index.html` has a canvas 120×120 (15 × 8), and `style.css` sets `image-rendering: pixelated` on it. Person: the maze looks blocky and sharp, not blurred, and each cell is one square tile.
15. **Font file.** Test: `GET /fonts/PressStart2P-Regular.ttf` returns status 200 and the same bytes as the file. `style.css` has an `@font-face` pointing to that path, and the body and buttons and inputs use it. Person: all text, including buttons and the seed field, is in the pixel font on a computer that does not have the font installed.
16. **Palette.** Test: each of the 7 hex codes appears in `style.css` or `game.js`, and no other colour hex codes appear. Person: a colour picker on the page background, passage, wall, wall shading, player, exit and text matches the table.

## Part 2: Files to create

All files go in `maze-starter/`.

| File | What it holds |
|---|---|
| `maze.py` | All game logic: maze generation, moves, timer, record, game store. No web code. |
| `server.py` | Small web server (`http.server` from the standard library). `python3 server.py` starts it on port 8000 and prints the URL. |
| `static/index.html` | Page: canvas, seed field, "Enter" button, "New maze" button, timer, status message, download link. |
| `static/style.css` | `@font-face` for the font, palette colours, pixelated canvas scaling. |
| `static/game.js` | Draws the grid as 8×8 tiles (walls shaded with `#29366f`). Sends key presses and button clicks to the server, shows the timer, and updates the download link. No game rules. |
| `tests/test_maze.py` | Tests for `maze.py` (written in the tests step). |
| `tests/test_server.py` | Tests for `server.py` routes and static files (written in the tests step). |
| `PLAN.md` | This plan. |

Also, in the build step: add a `maze-starter/` row to `knowledge/lab-structure.md`, because the root `CLAUDE.md` asks for knowledge pages to stay up to date.

Maze generation method: recursive backtracking on the cells whose row and column are both even (0, 2, …, 14), which is 8×8 = 64 cells, using `random.Random(seed)`. This always gives a path between any two even cells, including the start and the exit. It also leaves 98 walls out of 225 cells (about 44%).

## Part 3: Python functions tests can call

### `maze.py`

| Name | Inputs | Output |
|---|---|---|
| `SIZE`, `START`, `EXIT`, `WALL`, `PASSAGE` | — | `15`, `(0, 0)`, `(14, 14)`, `"#"`, `"."` |
| `generate_maze(seed)` | `seed: int` | `list[str]`: 15 strings of 15 `#`/`.` characters |
| `parse_seed(text)` | `text: str` | `int` from 0 to 999999999. Raises `ValueError` otherwise. Spaces at either end are ignored. |
| `new_seed()` | — | a random `int` from 0 to 999999999 |
| `Game(seed, now)` | `seed: int`, `now: float` | new game. Attributes: `seed`, `grid`, `player` (tuple), `complete` (bool), `presses` (list) |
| `Game.press(key, now)` | `key: str` (`"ArrowUp"`, `"ArrowDown"`, `"ArrowLeft"`, `"ArrowRight"`, `"r"`, `"R"`), `now: float` | `None`. Updates player, timer and presses. Other keys are ignored and not recorded. |
| `Game.elapsed(now)` | `now: float` | `float` seconds, following the timer rule in row 11 |
| `Game.state(now)` | `now: float` | `dict` with `seed`, `grid`, `player` `[r, c]`, `exit` `[14, 14]`, `complete`, `running`, `elapsed` |
| `Game.record()` | — | `dict` with `seed`, `presses` `[{"key", "time"}]`, `result` `{"complete", "time"}` |
| `Game.record_json()` | — | `str`: `json.dumps(record(), indent=2)` |
| `GameStore()` | — | empty store |
| `GameStore.new_game(seed, now)` | `seed: int` or `None` (None means `new_seed()`), `now: float` | `str` game id, new and unique each time |
| `GameStore.get(game_id)` | `game_id: str` | `Game`. Raises `KeyError` if unknown. |

### `server.py`

| Name | Inputs | Output |
|---|---|---|
| `handle_request(store, method, path, body, now)` | `store: GameStore`, `method: str` (`"GET"`/`"POST"`), `path: str` (may include `?query`), `body: bytes`, `now: float` | `(status: int, headers: dict, body: bytes)`. Tests call this directly, with no network. |
| `main(port=8000)` | `port: int` | Runs the server until Ctrl+C. Run by `python3 server.py`. |

Routes inside `handle_request`:

- `GET /` returns `static/index.html`.
- `GET /static/style.css` and `GET /static/game.js` return those files.
- `GET /fonts/PressStart2P-Regular.ttf` returns the font.
- `POST /api/new` with body `{"seed": "123"}` or `{}` returns `{"game_id", …state}`, or 400 with `{"error"}`.
- `POST /api/press` with body `{"game_id", "key"}` returns the state, or 404 if the id is unknown.
- `GET /api/state?game_id=…` returns the state. It is used after a page reload.
- `GET /api/record?game_id=…` returns the record JSON with `Content-Disposition: attachment; filename="maze-<seed>.json"`.
- Any other path returns 404. Only the files listed above are served.

## Verification

From `maze-starter/`:

1. Run `python3 -m unittest discover -s tests -v`. This finds and runs every test in `tests/`, and every test should pass.
2. Run `python3 server.py`, open `http://localhost:8000`, and go through the "Person" checks for rows 6–16, using two tabs for row 13.
