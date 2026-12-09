"""Tests for maze.py (the game rules).

Every expected result comes from REQUIREMENTS.md. The function names and the
decisions the requirements leave open come from PLAN.md. Each test class names
the requirement row it checks.

Run from maze-starter/:  python3 -m unittest discover -s tests -v
"""

import functools
import json
import os
import subprocess
import sys
import unittest
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import maze  # noqa: E402  (the game code this file tests)

SIZE = 15                       # Row 1: 15 by 15 cells
START = (0, 0)                  # Row 2: top-left cell
EXIT = (SIZE - 1, SIZE - 1)     # Row 2: bottom-right cell
SEEDS = range(200)              # PLAN: seeds 0-199 are checked
MAX_SEED = 999_999_999          # PLAN: a seed is 0 to 999999999

ARROWS = {
    "ArrowUp": (-1, 0),
    "ArrowDown": (1, 0),
    "ArrowLeft": (0, -1),
    "ArrowRight": (0, 1),
}
OPPOSITE = {
    "ArrowUp": "ArrowDown",
    "ArrowDown": "ArrowUp",
    "ArrowLeft": "ArrowRight",
    "ArrowRight": "ArrowLeft",
}


@functools.lru_cache(maxsize=None)
def maze_for(seed):
    """One maze per seed, made once and shared by the tests that only read it."""
    return tuple(maze.generate_maze(seed))


def target(grid, pos, key):
    """The cell an arrow key leads to, or None if it is a wall or off the grid."""
    dr, dc = ARROWS[key]
    r, c = pos[0] + dr, pos[1] + dc
    if 0 <= r < SIZE and 0 <= c < SIZE and grid[r][c] == ".":
        return (r, c)
    return None


def find_path(grid, start=START, goal=EXIT):
    """Breadth-first search written in this test, not taken from maze.py.

    Moves up, down, left and right through '.' cells. Returns the arrow keys
    that lead from start to goal, or None if there is no path.
    """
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
        for key in ARROWS:
            nxt = target(grid, cell, key)
            if nxt is not None and nxt not in came_from:
                came_from[nxt] = (cell, key)
                queue.append(nxt)
    return None


def path_for(seed):
    path = find_path(maze_for(seed))
    if path is None:
        raise AssertionError(f"seed {seed}: no path from start to exit")
    return path


class Row01Size(unittest.TestCase):
    """Row 1: every maze is 15 by 15 cells."""

    def test_constants(self):
        self.assertEqual(maze.SIZE, 15)
        self.assertEqual(maze.WALL, "#")
        self.assertEqual(maze.PASSAGE, ".")

    def test_grid_is_15_strings_of_15_wall_or_passage_characters(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                grid = maze.generate_maze(seed)
                self.assertIsInstance(grid, list)
                self.assertEqual(len(grid), SIZE)
                for row in grid:
                    self.assertIsInstance(row, str)
                    self.assertEqual(len(row), SIZE)
                    self.assertLessEqual(set(row), {"#", "."})


class Row02StartAndExit(unittest.TestCase):
    """Row 2: the start is the top-left cell and the exit is the bottom-right cell."""

    def test_constants(self):
        self.assertEqual(maze.START, (0, 0))
        self.assertEqual(maze.EXIT, (14, 14))

    def test_start_and_exit_are_passages(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                grid = maze_for(seed)
                self.assertEqual(grid[0][0], ".")
                self.assertEqual(grid[14][14], ".")

    def test_new_game_starts_at_top_left(self):
        game = maze.Game(7, 0.0)
        self.assertEqual(game.seed, 7)
        self.assertEqual(game.grid, maze.generate_maze(7))
        self.assertEqual(game.player, (0, 0))
        self.assertIs(game.complete, False)
        self.assertEqual(game.presses, [])

    def test_state_shows_start_and_exit(self):
        state = maze.Game(7, 0.0).state(0.0)
        self.assertEqual(state["seed"], 7)
        self.assertEqual(state["grid"], maze.generate_maze(7))
        self.assertEqual(list(state["player"]), [0, 0])
        self.assertEqual(list(state["exit"]), [14, 14])
        self.assertIs(state["complete"], False)
        self.assertIs(state["running"], False)
        self.assertEqual(state["elapsed"], 0)

    def test_state_is_json_ready(self):
        state = maze.Game(7, 0.0).state(0.0)
        self.assertEqual(json.loads(json.dumps(state))["exit"], [14, 14])


class Row03PathExists(unittest.TestCase):
    """Row 3: every maze has a path from the start to the exit."""

    def test_path_from_start_to_exit(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.assertIsNotNone(find_path(maze_for(seed)))


class Row04SameSeedSameMaze(unittest.TestCase):
    """Row 4: the same seed always produces the same maze."""

    def test_two_calls_give_equal_grids(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.assertEqual(maze.generate_maze(seed), maze.generate_maze(seed))

    def test_separate_process_gives_the_same_maze(self):
        code = "import json, maze; print(json.dumps(maze.generate_maze(42)))"
        env = dict(os.environ, PYTHONHASHSEED="12345")
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), maze.generate_maze(42))

    def test_different_seeds_give_different_mazes(self):
        mazes = {tuple(maze.generate_maze(seed)) for seed in range(10)}
        self.assertGreaterEqual(len(mazes), 2)


class Row05Walls(unittest.TestCase):
    """Row 5: at least 30% of the cells are walls (30% of 225 is 67.5, so 68)."""

    def test_at_least_68_walls(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                walls = sum(row.count("#") for row in maze_for(seed))
                self.assertGreaterEqual(walls, 68)


class Row06OneCellPerArrow(unittest.TestCase):
    """Row 6: each arrow key moves the player one cell.

    PLAN: a move into a wall or off the edge leaves the player where they are.
    """

    def test_off_the_edge_at_start_does_not_move(self):
        game = maze.Game(0, 0.0)
        game.press("ArrowUp", 1.0)
        self.assertEqual(game.player, (0, 0))
        game.press("ArrowLeft", 2.0)
        self.assertEqual(game.player, (0, 0))

    def test_every_arrow_along_the_path(self):
        """At every cell on the way to the exit, try all four arrows.

        A passage target moves the player exactly one cell (then the test steps
        back). A wall or the edge leaves the player where they are.
        """
        bumps = 0
        for seed in range(50):
            with self.subTest(seed=seed):
                grid = maze_for(seed)
                game = maze.Game(seed, 0.0)
                now = 0.0
                for step in path_for(seed):
                    here = game.player
                    for key in ARROWS:
                        expected = target(grid, here, key)
                        if expected == EXIT:
                            continue  # reaching the exit ends the game (row 7)
                        now += 1.0
                        game.press(key, now)
                        if expected is None:
                            bumps += 1
                            self.assertEqual(game.player, here, f"{key} from {here}")
                        else:
                            self.assertEqual(game.player, expected, f"{key} from {here}")
                            now += 1.0
                            game.press(OPPOSITE[key], now)
                            self.assertEqual(game.player, here)
                    now += 1.0
                    game.press(step, now)
                    self.assertEqual(game.player, target(grid, here, step))
                self.assertEqual(game.player, EXIT)
        self.assertGreater(bumps, 0)

    def test_player_is_a_tuple(self):
        seed = 3
        game = maze.Game(seed, 0.0)
        game.press(path_for(seed)[0], 1.0)
        self.assertIsInstance(game.player, tuple)

    def test_other_keys_are_ignored(self):
        game = maze.Game(5, 0.0)
        for key in ["x", "Enter", " ", "w", "ArrowSomewhere"]:
            game.press(key, 1.0)
        self.assertEqual(game.player, (0, 0))
        self.assertEqual(game.presses, [])


class Row07CompleteAtExit(unittest.TestCase):
    """Row 7: the game is complete when the player reaches the exit."""

    def test_complete_on_the_last_move_and_not_before(self):
        for seed in range(50):
            with self.subTest(seed=seed):
                game = maze.Game(seed, 0.0)
                path = path_for(seed)
                for i, key in enumerate(path, start=1):
                    self.assertIs(game.complete, False)
                    game.press(key, float(i))
                self.assertEqual(game.player, EXIT)
                self.assertIs(game.complete, True)
                self.assertIs(game.state(float(len(path)))["complete"], True)

    def test_keys_do_nothing_after_the_exit(self):
        """PLAN: once the game is complete, arrow keys and R do nothing."""
        seed = 11
        game = maze.Game(seed, 0.0)
        path = path_for(seed)
        for i, key in enumerate(path, start=1):
            game.press(key, float(i))
        now = float(len(path))
        for key in ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight", "r", "R"]:
            now += 1.0
            game.press(key, now)
            self.assertEqual(game.player, EXIT, key)
            self.assertIs(game.complete, True, key)


class Row08RReset(unittest.TestCase):
    """Row 8: the R key returns the player to the start."""

    def _moved_game(self, seed):
        game = maze.Game(seed, 0.0)
        path = path_for(seed)
        for i, key in enumerate(path[:5], start=1):
            game.press(key, float(i))
        self.assertNotEqual(game.player, (0, 0))
        return game

    def test_lowercase_r(self):
        game = self._moved_game(4)
        game.press("r", 10.0)
        self.assertEqual(game.player, (0, 0))
        self.assertIs(game.complete, False)

    def test_uppercase_r(self):
        game = self._moved_game(4)
        game.press("R", 10.0)
        self.assertEqual(game.player, (0, 0))
        self.assertIs(game.complete, False)

    def test_exit_can_be_reached_after_reset(self):
        seed = 4
        game = self._moved_game(seed)
        game.press("R", 10.0)
        for i, key in enumerate(path_for(seed), start=11):
            game.press(key, float(i))
        self.assertIs(game.complete, True)


class Row09And10Seeds(unittest.TestCase):
    """Rows 9 and 10: a new maze comes from a new seed, or from a typed seed.

    PLAN: a seed is a whole number from 0 to 999999999. Spaces at either end
    are ignored. Anything else raises ValueError.
    """

    def test_parse_seed_accepts(self):
        self.assertEqual(maze.parse_seed("0"), 0)
        self.assertEqual(maze.parse_seed("999999999"), 999_999_999)
        self.assertEqual(maze.parse_seed("12345"), 12345)
        self.assertEqual(maze.parse_seed("  42 "), 42)

    def test_parse_seed_rejects(self):
        for text in ["", "   ", "-1", "1.5", "abc", "1000000000", "12a", "1 2"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    maze.parse_seed(text)

    def test_new_seed_is_in_range(self):
        seeds = [maze.new_seed() for _ in range(100)]
        for seed in seeds:
            self.assertIsInstance(seed, int)
            self.assertGreaterEqual(seed, 0)
            self.assertLessEqual(seed, MAX_SEED)
        self.assertGreaterEqual(len(set(seeds)), 2)

    def test_largest_seed_makes_a_valid_maze(self):
        grid = maze.generate_maze(MAX_SEED)
        self.assertEqual(len(grid), SIZE)
        self.assertIsNotNone(find_path(grid))


class Row11Timer(unittest.TestCase):
    """Row 11: the timer runs from the first move until the game is complete.

    PLAN: the timer starts at the first arrow key press that actually moves
    the player. R does not stop it.
    """

    def _wall_seed(self):
        """A seed where a wall is right next to the start, if seeds 0-199 have one."""
        for seed in SEEDS:
            grid = maze_for(seed)
            if grid[0][1] == "#":
                return seed, "ArrowRight"
            if grid[1][0] == "#":
                return seed, "ArrowDown"
        return 0, None

    def test_timer_timeline(self):
        seed, wall_key = self._wall_seed()
        game = maze.Game(seed, 0.0)
        self.assertEqual(game.elapsed(0.0), 0)
        self.assertEqual(game.elapsed(100.0), 0)

        # Bumping into the edge or a wall does not start the timer.
        game.press("ArrowUp", 2.0)
        if wall_key:
            game.press(wall_key, 5.0)
        self.assertEqual(game.player, (0, 0))
        self.assertEqual(game.elapsed(5.0), 0)
        self.assertEqual(game.elapsed(9.0), 0)
        self.assertIs(game.state(9.0)["running"], False)

        # The first real move happens at t=10.
        path = path_for(seed)
        game.press(path[0], 10.0)
        self.assertAlmostEqual(game.elapsed(13.0), 3.0)
        self.assertIs(game.state(13.0)["running"], True)
        self.assertAlmostEqual(game.state(13.0)["elapsed"], 3.0)

        # The exit is reached at exactly t=20.
        rest = path[1:]
        for i, key in enumerate(rest, start=1):
            game.press(key, 10.0 + 10.0 * i / len(rest))
        self.assertIs(game.complete, True)
        self.assertAlmostEqual(game.elapsed(20.0), 10.0)
        self.assertAlmostEqual(game.elapsed(50.0), 10.0)
        self.assertIs(game.state(50.0)["running"], False)
        self.assertAlmostEqual(game.state(50.0)["elapsed"], 10.0)

    def test_r_does_not_stop_the_timer(self):
        seed = 2
        game = maze.Game(seed, 0.0)
        game.press(path_for(seed)[0], 10.0)
        game.press("R", 12.0)
        self.assertEqual(game.player, (0, 0))
        self.assertAlmostEqual(game.elapsed(15.0), 5.0)
        self.assertIs(game.state(15.0)["running"], True)

    def test_r_before_any_move_does_not_start_the_timer(self):
        game = maze.Game(2, 0.0)
        game.press("r", 3.0)
        self.assertEqual(game.elapsed(8.0), 0)


class Row12Record(unittest.TestCase):
    """Row 12: the record is indented JSON with the seed, each key press with
    its time, and the result.

    PLAN: times are seconds since the maze was made, rounded to 3 decimals.
    Every accepted key press is recorded, including wall bumps and R.
    """

    def test_record_of_an_unfinished_game(self):
        seed = 6
        path = path_for(seed)
        game = maze.Game(seed, 100.0)
        game.press("ArrowUp", 100.5)       # bump into the edge: recorded
        game.press("x", 101.0)             # not a game key: ignored
        game.press(path[0], 101.23456)     # real move: time rounds to 1.235
        game.press("R", 102.125)           # reset: recorded
        game.press("Enter", 102.5)         # not a game key: ignored
        game.press("r", 103.0004)          # reset: time rounds to 3.0

        record = game.record()
        self.assertEqual(record["seed"], seed)
        self.assertEqual(
            [p["key"] for p in record["presses"]],
            ["ArrowUp", path[0], "R", "r"],
        )
        for press, expected in zip(record["presses"], [0.5, 1.235, 2.125, 3.0]):
            self.assertEqual(set(press), {"key", "time"})
            self.assertAlmostEqual(press["time"], expected, places=9)
        self.assertEqual(record["result"], {"complete": False, "time": None})

    def test_record_of_a_finished_game(self):
        seed = 8
        path = path_for(seed)
        game = maze.Game(seed, 0.0)
        game.press(path[0], 10.0)
        rest = path[1:]
        for i, key in enumerate(rest, start=1):
            game.press(key, 10.0 + 10.0 * i / len(rest))

        record = game.record()
        self.assertEqual(len(record["presses"]), len(path))
        self.assertEqual([p["key"] for p in record["presses"]], path)
        self.assertAlmostEqual(record["presses"][0]["time"], 10.0)
        self.assertAlmostEqual(record["presses"][-1]["time"], 20.0)
        self.assertIs(record["result"]["complete"], True)
        self.assertAlmostEqual(record["result"]["time"], 10.0)

    def test_record_json_is_indented_json(self):
        seed = 6
        game = maze.Game(seed, 0.0)
        game.press("ArrowUp", 1.0)
        text = game.record_json()
        self.assertIsInstance(text, str)
        self.assertIn("\n ", text)
        data = json.loads(text)
        self.assertLessEqual({"seed", "presses", "result"}, set(data))
        self.assertEqual(data, json.loads(json.dumps(game.record())))
        self.assertEqual(data["seed"], seed)
        self.assertEqual(data["presses"][0]["key"], "ArrowUp")


class Row13OneGamePerTab(unittest.TestCase):
    """Row 13: each browser tab has its own game (PLAN: a GameStore keeps many games)."""

    def test_ids_are_new_and_unique(self):
        store = maze.GameStore()
        ids = [store.new_game(1, 0.0) for _ in range(50)]
        for game_id in ids:
            self.assertIsInstance(game_id, str)
        self.assertEqual(len(set(ids)), 50)

    def test_get_returns_the_game(self):
        store = maze.GameStore()
        game_id = store.new_game(12345, 0.0)
        game = store.get(game_id)
        self.assertIsInstance(game, maze.Game)
        self.assertEqual(game.seed, 12345)
        self.assertEqual(game.grid, maze.generate_maze(12345))

    def test_no_seed_means_a_new_seed(self):
        store = maze.GameStore()
        game = store.get(store.new_game(None, 0.0))
        self.assertIsInstance(game.seed, int)
        self.assertGreaterEqual(game.seed, 0)
        self.assertLessEqual(game.seed, MAX_SEED)
        self.assertEqual(game.grid, maze.generate_maze(game.seed))

    def test_unknown_id_raises_key_error(self):
        store = maze.GameStore()
        store.new_game(1, 0.0)
        with self.assertRaises(KeyError):
            store.get("no-such-game")

    def test_a_press_in_one_game_does_not_change_the_other(self):
        seed = 9  # same maze in both, so the same keys are valid in both
        store = maze.GameStore()
        id_a = store.new_game(seed, 0.0)
        id_b = store.new_game(seed, 0.0)
        a, b = store.get(id_a), store.get(id_b)
        self.assertIsNot(a, b)

        path = path_for(seed)
        a.press(path[0], 10.0)
        a.press(path[1], 11.0)
        self.assertNotEqual(a.player, (0, 0))

        b = store.get(id_b)
        self.assertEqual(b.player, (0, 0))
        self.assertEqual(b.presses, [])
        self.assertEqual(b.elapsed(15.0), 0)
        self.assertEqual(b.record()["presses"], [])
        self.assertAlmostEqual(store.get(id_a).elapsed(15.0), 5.0)


class NothingToInstall(unittest.TestCase):
    """Requirements: nothing else needs to be installed (standard library only)."""

    def test_maze_and_server_import_only_the_standard_library(self):
        import ast

        allowed = set(sys.stdlib_module_names) | {"maze", "server"}
        for name in ["maze.py", "server.py"]:
            with self.subTest(file=name):
                with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        modules = [alias.name for alias in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.level == 0:
                        modules = [node.module]
                    else:
                        continue
                    for module in modules:
                        self.assertIn(module.split(".")[0], allowed)


if __name__ == "__main__":
    unittest.main()
