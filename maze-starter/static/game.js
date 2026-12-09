// Draws the maze and sends key presses to the server. No game rules live here:
// the server (maze.py) decides every move, the timer and completion.
(function () {
  "use strict";

  var TILE = 8; // each cell is an 8 by 8 pixel tile
  var COLORS = {
    passage: "#14142b",
    wall: "#3b5dc9",
    shade: "#29366f",
    player: "#ffcd75",
    exit: "#38b764",
  };
  var GAME_KEYS = { ArrowUp: 1, ArrowDown: 1, ArrowLeft: 1, ArrowRight: 1, r: 1, R: 1 };

  // 8x8 sprites: "1" is a coloured pixel, "0" shows the tile under it.
  var PLAYER_SPRITE = [
    "00111100",
    "01111110",
    "11011011",
    "11111111",
    "11111111",
    "10111101",
    "11000011",
    "01111110",
  ];
  var EXIT_SPRITE = [
    "11111111",
    "10000001",
    "10111101",
    "10100101",
    "10100101",
    "10111101",
    "10000001",
    "11111111",
  ];

  var canvas = document.getElementById("maze");
  var ctx = canvas.getContext("2d");
  var seedInput = document.getElementById("seed");
  var seedForm = document.getElementById("seed-form");
  var newButton = document.getElementById("new-maze");
  var recordLink = document.getElementById("record");
  var timerText = document.getElementById("timer");
  var statusText = document.getElementById("status");

  var gameId = null;
  var state = null;
  var stateReceivedAt = 0; // performance.now() when state arrived
  var queue = Promise.resolve(); // key presses are sent one after another

  function storageGet(key) {
    try { return window.sessionStorage.getItem(key); } catch (e) { return null; }
  }
  function storageSet(key, value) {
    try { window.sessionStorage.setItem(key, value); } catch (e) { /* ignore */ }
  }

  function api(method, url, body) {
    var options = { method: method, headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return fetch(url, options).then(function (res) {
      return res.json().then(function (data) {
        return { ok: res.ok, status: res.status, data: data };
      });
    });
  }

  // ---- drawing ----

  function drawSprite(sprite, row, col, color) {
    ctx.fillStyle = color;
    for (var y = 0; y < TILE; y++) {
      for (var x = 0; x < TILE; x++) {
        if (sprite[y].charAt(x) === "1") {
          ctx.fillRect(col * TILE + x, row * TILE + y, 1, 1);
        }
      }
    }
  }

  function drawWall(row, col) {
    var x = col * TILE;
    var y = row * TILE;
    ctx.fillStyle = COLORS.wall;
    ctx.fillRect(x, y, TILE, TILE);
    // Shading: bottom and right edges, plus a brick seam.
    ctx.fillStyle = COLORS.shade;
    ctx.fillRect(x, y + TILE - 1, TILE, 1);
    ctx.fillRect(x + TILE - 1, y, 1, TILE);
    ctx.fillRect(x, y + 3, TILE, 1);
    ctx.fillRect(x + 3, y, 1, 3);
    ctx.fillRect(x + 1, y + 4, 1, 3);
    ctx.fillRect(x + 5, y + 4, 1, 3);
  }

  function draw() {
    if (!state) return;
    ctx.fillStyle = COLORS.passage;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (var r = 0; r < state.grid.length; r++) {
      for (var c = 0; c < state.grid[r].length; c++) {
        if (state.grid[r].charAt(c) === "#") drawWall(r, c);
      }
    }
    drawSprite(EXIT_SPRITE, state.exit[0], state.exit[1], COLORS.exit);
    drawSprite(PLAYER_SPRITE, state.player[0], state.player[1], COLORS.player);
  }

  // ---- timer and status ----

  function currentElapsed() {
    if (!state) return 0;
    if (!state.running) return state.elapsed;
    return state.elapsed + (performance.now() - stateReceivedAt) / 1000;
  }

  function showTimer() {
    timerText.textContent = currentElapsed().toFixed(1);
  }

  function setStatus(text, kind) {
    statusText.textContent = text;
    statusText.className = kind || "";
  }

  function showState(newState) {
    state = newState;
    stateReceivedAt = performance.now();
    if (document.activeElement !== seedInput) seedInput.value = String(state.seed);
    recordLink.href = "/api/record?game_id=" + encodeURIComponent(gameId);
    if (state.complete) setStatus("Complete!", "done");
    else if (state.running) setStatus("Go!");
    else setStatus("Ready");
    draw();
    showTimer();
  }

  function tick() {
    if (state && state.running) showTimer();
    window.requestAnimationFrame(tick);
  }

  // ---- talking to the server ----

  function startGame(seedText) {
    var body = seedText === undefined ? {} : { seed: seedText };
    return api("POST", "/api/new", body).then(function (res) {
      if (!res.ok) {
        setStatus(res.data.error || "Could not make that maze.", "error");
        return;
      }
      gameId = res.data.game_id;
      storageSet("mazeGameId", gameId);
      seedInput.value = String(res.data.seed);
      showState(res.data);
    }).catch(function () {
      setStatus("Server not reachable.", "error");
    });
  }

  function sendKey(key) {
    queue = queue.then(function () {
      if (!gameId) return;
      return api("POST", "/api/press", { game_id: gameId, key: key }).then(function (res) {
        if (res.ok) showState(res.data);
        else if (res.status === 404) return startGame();
      });
    }).catch(function () {
      setStatus("Server not reachable.", "error");
    });
  }

  function resume() {
    var saved = storageGet("mazeGameId");
    if (!saved) return startGame();
    return api("GET", "/api/state?game_id=" + encodeURIComponent(saved)).then(function (res) {
      if (!res.ok) return startGame();
      gameId = saved;
      showState(res.data);
    }).catch(function () {
      setStatus("Server not reachable.", "error");
    });
  }

  // ---- input ----

  document.addEventListener("keydown", function (event) {
    if (!GAME_KEYS[event.key]) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (document.activeElement === seedInput) return; // typing a seed
    event.preventDefault(); // stop arrow keys from scrolling the page
    sendKey(event.key);
  });

  seedForm.addEventListener("submit", function (event) {
    event.preventDefault();
    var text = seedInput.value;
    queue = queue.then(function () { return startGame(text); }).then(function () {
      seedInput.blur();
    });
  });

  newButton.addEventListener("click", function () {
    newButton.blur();
    queue = queue.then(function () { return startGame(); });
  });

  recordLink.addEventListener("click", function (event) {
    if (!gameId) event.preventDefault();
  });

  resume();
  tick();
})();
