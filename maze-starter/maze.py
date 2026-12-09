"""Maze game rules: maze generation, moves, timer, record and game store.

No web code lives here. Every function that needs the time takes it as a
`now` argument in seconds, so tests can pass exact numbers.
"""

import json
import random
import secrets

SIZE = 15
START = (0, 0)
EXIT = (SIZE - 1, SIZE - 1)
WALL = "#"
PASSAGE = "."
MAX_SEED = 999_999_999

MOVES = {
    "ArrowUp": (-1, 0),
    "ArrowDown": (1, 0),
    "ArrowLeft": (0, -1),
    "ArrowRight": (0, 1),
}
RESET_KEYS = {"r", "R"}


def generate_maze(seed):
    """Return a 15x15 maze as 15 strings of '#' (wall) and '.' (passage).

    Recursive backtracking over the cells whose row and column are both even.
    Every even cell ends up connected, so the start and the exit always have a
    path between them. The same seed always gives the same maze.
    """
    rng = random.Random(seed)
    cells = [[WALL] * SIZE for _ in range(SIZE)]
    cells[0][0] = PASSAGE
    stack = [START]
    while stack:
        r, c = stack[-1]
        options = []
        for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < SIZE and 0 <= nc < SIZE and cells[nr][nc] == WALL:
                options.append((nr, nc))
        if not options:
            stack.pop()
            continue
        nr, nc = rng.choice(options)
        cells[(r + nr) // 2][(c + nc) // 2] = PASSAGE
        cells[nr][nc] = PASSAGE
        stack.append((nr, nc))
    return ["".join(row) for row in cells]


def parse_seed(text):
    """Turn typed text into a seed from 0 to 999999999, or raise ValueError."""
    text = text.strip()
    if not text.isascii() or not text.isdigit():
        raise ValueError("The seed must be a whole number from 0 to 999999999.")
    seed = int(text)
    if seed > MAX_SEED:
        raise ValueError("The seed must be a whole number from 0 to 999999999.")
    return seed


def new_seed():
    """Return a random seed from 0 to 999999999."""
    return secrets.randbelow(MAX_SEED + 1)


class Game:
    """One game: a maze, the player's position, the timer and the key presses."""

    def __init__(self, seed, now):
        self.seed = seed
        self.grid = generate_maze(seed)
        self.player = START
        self.complete = False
        self.presses = []
        self.created_at = now
        self.started_at = None    # time of the first move that moved the player
        self.finished_at = None   # time the player reached the exit

    def press(self, key, now):
        """Apply one key press. Keys that are not arrows or R are ignored."""
        if key not in MOVES and key not in RESET_KEYS:
            return
        if self.complete:
            return
        self.presses.append({"key": key, "time": round(now - self.created_at, 3)})
        if key in RESET_KEYS:
            self.player = START
            return
        dr, dc = MOVES[key]
        r, c = self.player[0] + dr, self.player[1] + dc
        if not (0 <= r < SIZE and 0 <= c < SIZE) or self.grid[r][c] != PASSAGE:
            return
        self.player = (r, c)
        if self.started_at is None:
            self.started_at = now
        if self.player == EXIT:
            self.complete = True
            self.finished_at = now

    def elapsed(self, now):
        """Seconds on the timer: 0 before the first move, frozen at the exit."""
        if self.started_at is None:
            return 0
        end = self.finished_at if self.finished_at is not None else now
        return end - self.started_at

    def state(self, now):
        """Everything the page needs to draw the game, ready for JSON."""
        return {
            "seed": self.seed,
            "grid": list(self.grid),
            "player": list(self.player),
            "exit": list(EXIT),
            "complete": self.complete,
            "running": self.started_at is not None and not self.complete,
            "elapsed": self.elapsed(now),
        }

    def record(self):
        """The game record: seed, each key press with its time, and the result."""
        time = None
        if self.complete:
            time = round(self.finished_at - self.started_at, 3)
        return {
            "seed": self.seed,
            "presses": [dict(p) for p in self.presses],
            "result": {"complete": self.complete, "time": time},
        }

    def record_json(self):
        return json.dumps(self.record(), indent=2)


class GameStore:
    """Many games, each under its own id (one per browser tab)."""

    def __init__(self):
        self._games = {}

    def new_game(self, seed, now):
        if seed is None:
            seed = new_seed()
        game_id = secrets.token_hex(16)
        while game_id in self._games:
            game_id = secrets.token_hex(16)
        self._games[game_id] = Game(seed, now)
        return game_id

    def get(self, game_id):
        return self._games[game_id]
