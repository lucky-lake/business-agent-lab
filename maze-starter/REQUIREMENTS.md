# Maze game requirements

The maze game runs in a browser. The command `python3 server.py` starts it. Nothing else needs to be installed.

## Maze

1. Every maze is 15 by 15 cells.
2. The start is the top-left cell and the exit is the bottom-right cell.
3. Every maze has a path from the start to the exit.
4. The same seed always produces the same maze.
5. At least 30% of the cells are walls.

## Play

6. Each arrow key moves the player one cell.
7. The game is complete when the player reaches the exit.
8. The R key returns the player to the start.
9. The "New maze" button makes a maze from a new seed.
10. The page shows the seed in a field. Typing a seed, then pressing the Enter key or clicking the "Enter" button, makes its maze.
11. The page shows a timer. The timer runs from the first move until the game is complete.
12. The page has a link that downloads a record of the game. The record is indented JSON with the seed, each key press with its time, and the result.
13. Each browser tab has its own game.

## Look

14. The game looks like 2D pixel art. Each cell is a tile of 8 by 8 pixels.
15. All text uses the font file `fonts/PressStart2P-Regular.ttf`. The file comes with this folder, so no computer needs the font installed.
16. The game uses this palette.

| Part | Colour |
| --- | --- |
| Page background | `#0b0b14` |
| Passage | `#14142b` |
| Wall | `#3b5dc9`, shaded with `#29366f` |
| Player | `#ffcd75` |
| Exit | `#38b764` |
| Text | `#f8f8f8` |
