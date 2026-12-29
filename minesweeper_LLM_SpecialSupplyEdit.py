# minesweeper_gui.py
#能工智人基于公开例程改写
#加入接口，使得Agent能够调用http接口游玩
#GUI操作，同时给出 HTTP 接口给 Agent 操作
'''


        @@@    .@@@                  @@@                                           @@@#
       #@@+....@@@*.......  *@@@@@@@@@@@@@@@@@@@@   @@@@@@@@@@@@@@@@@@@@           @@@#
       @@@ #@@@@@@@@@@@@@*         *@@@@*.          @@@..............@@@   @@@.    @@@#    #@@@
      @@@     @@@-          @@@@@@@@@-+@@@@@@@@@=   @@@@@@@@@@@@@@@@@@@@   @@@.    @@@#    #@@@
     @@@@ %@@@@@@@@@@@@@@@.##@@%#############%@%##  @@@  @%   @@@   :@     @@@.    @@@#    #@@@
    @@@@@    @@@           @@@@@@@@@@@@@@@@@@@@@@%  @@@  %@@@ @@@ @@@@     @@@.    @@@#    #@@@
    @@#@@   %@@@@@@@@@@@@    ::::::::::::  .@@@     @@@@@@@@@@@@@@@@@@@@-  @@@.    @@@#    #@@@
    * #@@   :--------@@@@    %@@@@@@@@@@*  .@@@    .@@@@@@@@@@@@@@@@@@@@-  @@@.    @@@#    #@@@
      #@@    @@@   @@@@      %@@:    %@@*  .@@@    @@@:  .@@@@@@@@@@@      @@@.    @@@#    #@@@
      #@@    %@@@@@@@        %@@@@@@@@@@*  =@@@    @@@@@@@@+  @@@  @@@@@%  @@@@@@@@@@@@@@@@@@@@
      #@@         %@@@@#     ...       -@@@@@@%    @@. @-     @@@     @%   ================%@@@
                      

'''
import argparse
import json
import random
import threading
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, field
from enum import Enum
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import urlsplit

# 难度
DIFFICULTIES = {
    "easy":   {"rows": 9,  "cols": 9,  "mines": 10},
    "medium": {"rows": 16, "cols": 16, "mines": 40},
    "hard":   {"rows": 16, "cols": 30, "mines": 99},
    "insane": {"rows": 20, "cols": 40, "mines": 200},
}

class GameState(str, Enum):
    READY = "ready"
    PLAYING = "playing"
    WON = "won"
    LOST = "lost"

@dataclass
class Cell:
    mine: bool = False
    revealed: bool = False
    flagged: bool = False
    adj: int = 0

@dataclass
class Board:
    rows: int
    cols: int
    mines: int
    cells: list = field(default_factory=list)
    state: GameState = GameState.READY
    first_click: bool = True
    revealed_count: int = 0
    flag_count: int = 0
    lock: threading.RLock = field(default_factory=threading.RLock)

    def __post_init__(self):
        self.reset()

    def reset(self):
        with self.lock:
            self.cells = [[Cell() for _ in range(self.cols)] for _ in range(self.rows)]
            self.state = GameState.READY
            self.first_click = True
            self.revealed_count = 0
            self.flag_count = 0

    def _place_mines(self, safe_r, safe_c):
        forbidden = {(safe_r + dr, safe_c + dc)
                     for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
        candidates = [(r, c) for r in range(self.rows) for c in range(self.cols)
                      if (r, c) not in forbidden]
        if len(candidates) < self.mines:
            candidates = [(r, c) for r in range(self.rows) for c in range(self.cols)
                          if (r, c) != (safe_r, safe_c)]
        random.shuffle(candidates)
        for r, c in candidates[: self.mines]:
            self.cells[r][c].mine = True
        for r in range(self.rows):
            for c in range(self.cols):
                if self.cells[r][c].mine:
                    continue
                cnt = 0
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < self.rows and 0 <= nc < self.cols:
                            if self.cells[nr][nc].mine:
                                cnt += 1
                self.cells[r][c].adj = cnt

    def _flood_reveal(self, r, c):
        stack = [(r, c)]
        while stack:
            cr, cc = stack.pop()
            cell = self.cells[cr][cc]
            if cell.revealed or cell.flagged:
                continue
            cell.revealed = True
            self.revealed_count += 1
            if cell.adj == 0 and not cell.mine:
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < self.rows and 0 <= nc < self.cols:
                            if not self.cells[nr][nc].revealed:
                                stack.append((nr, nc))

    def reveal(self, r, c):
        with self.lock:
            if self.state in (GameState.WON, GameState.LOST):
                return "game_over"
            if not (isinstance(r, int) and not isinstance(r, bool)
                    and isinstance(c, int) and not isinstance(c, bool)
                    and 0 <= r < self.rows and 0 <= c < self.cols):
                return "out_of_bounds"
            cell = self.cells[r][c]
            if cell.revealed:
                return "already"
            if cell.flagged:
                return "flagged"
            if self.first_click:
                self._place_mines(r, c)
                self.first_click = False
            self.state = GameState.PLAYING
            if cell.mine:
                cell.revealed = True
                self.state = GameState.LOST
                return "mine"
            self._flood_reveal(r, c)
            self._check_win()
            return "ok"

    def toggle_flag(self, r, c, desired: Optional[bool] = None):
        with self.lock:
            if self.state in (GameState.WON, GameState.LOST):
                return "game_over"
            if not (isinstance(r, int) and not isinstance(r, bool)
                    and isinstance(c, int) and not isinstance(c, bool)
                    and 0 <= r < self.rows and 0 <= c < self.cols):
                return "out_of_bounds"
            cell = self.cells[r][c]
            if cell.revealed:
                return "already_revealed"
            target = (not cell.flagged) if desired is None else bool(desired)
            if target == cell.flagged:
                return "noop"
            if target and self.flag_count >= self.mines:
                return "no_flags_left"
            cell.flagged = target
            self.flag_count += 1 if target else -1
            if self.state == GameState.READY:
                self.state = GameState.PLAYING
            return "ok"

    def _check_win(self):
        if self.revealed_count >= self.rows * self.cols - self.mines:
            self.state = GameState.WON

    def to_dict(self, reveal_all=False):
        with self.lock:
            reveal_all = reveal_all or self.state == GameState.LOST
            grid = []
            for r in range(self.rows):
                row = []
                for c in range(self.cols):
                    cell = self.cells[r][c]
                    if cell.revealed or reveal_all:
                        row.append("M" if cell.mine else (str(cell.adj) if cell.adj else "_"))
                    elif cell.flagged:
                        row.append("F")
                    else:
                        row.append("#")
                grid.append(row)
            return {
                "rows": self.rows, "cols": self.cols, "mines": self.mines,
                "state": self.state.value,
                "flags_left": self.mines - self.flag_count,
                "revealed": self.revealed_count,
                "safe_total": self.rows * self.cols - self.mines,
                "grid": grid,
            }


# 全局应用状态
class App:
    def __init__(self, difficulty="easy"):
        self.difficulty = difficulty
        self.board = Board(**DIFFICULTIES[difficulty])
        self.version = 0             # 每次变更 +1，GUI 据此重绘
        self.lock = threading.RLock()

    def apply_action(self, action):
        with self.lock:
            if not isinstance(action, dict):
                return {"error": "bad_action"}, -0.1, False
            t = action.get("type")
            r, c = action.get("r"), action.get("c")
            reward, info = 0.0, {}

            if t == "reset":
                diff = action.get("difficulty")
                if diff is None:
                    diff = self.difficulty
                if not isinstance(diff, str) or diff not in DIFFICULTIES:
                    return {"error": "bad_difficulty"}, 0.0, False
                self.difficulty = diff
                self.board = Board(**DIFFICULTIES[diff])
                self.version += 1
                return self.board.to_dict(), 0.0, False

            if t == "reveal":
                res = self.board.reveal(r, c)
                info["result"] = res
                reward = {"ok": 1.0, "mine": -10.0}.get(res, -0.1)
            elif t == "flag":
                res = self.board.toggle_flag(r, c, desired=True)
                info["result"] = res
                reward = 0.0 if res in ("ok", "noop") else -0.1
            elif t == "unflag":
                res = self.board.toggle_flag(r, c, desired=False)
                info["result"] = res
                reward = 0.0 if res in ("ok", "noop") else -0.1
            else:
                return {"error": "bad_action"}, -0.1, False

            if self.board.state == GameState.WON:
                reward += 50.0
            done = self.board.state in (GameState.WON, GameState.LOST)
            self.version += 1
            return self.board.to_dict(), reward, done

    def snapshot(self):
        with self.lock:
            return self.board.to_dict()


# HTTP 接口（给 LLM）
def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self):
            path = urlsplit(self.path).path.rstrip("/") or "/"
            if path == "/state":
                self._send(200, {"state": app.snapshot()})
            elif path in ("/", "/help"):
                self._send(200, {
                    "endpoints": {
                        "GET /state": "获取当前棋盘状态",
                        "POST /action": "执行动作, body=action json",
                        "POST /reset": "重开, 可选 body={\"difficulty\":...}",
                    },
                    "difficulty": app.difficulty,
                    "actions": {
                        "reveal": {"type": "reveal", "r": 0, "c": 0},
                        "flag":   {"type": "flag",   "r": 0, "c": 0},
                        "unflag": {"type": "unflag", "r": 0, "c": 0},
                    },
                })
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            path = urlsplit(self.path).path.rstrip("/") or "/"
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"error": "invalid_json"})
            if not isinstance(body, dict):
                return self._send(400, {"error": "body_must_be_object"})

            if path == "/action":
                state, reward, done = app.apply_action(body)
                code = 400 if isinstance(state, dict) and "error" in state else 200
                return self._send(code, {"state": state, "reward": reward, "done": done})
            if path == "/reset":
                diff = body.get("difficulty")
                if diff is None:
                    diff = app.difficulty
                state, _, _ = app.apply_action({"type": "reset", "difficulty": diff})
                code = 400 if isinstance(state, dict) and "error" in state else 200
                return self._send(code, {"state": state})
            self._send(404, {"error": "not_found"})

        def log_message(self, *args):
            pass  # 静默

    return Handler


def start_http_server(app: App, host: str, port: int):
    server = ThreadingHTTPServer((host, port), make_handler(app))
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server


# GUI
NUMBER_COLORS = {
    1: "#1e88e5", 2: "#43a047", 3: "#e53935", 4: "#8e24aa",
    5: "#fb8c00", 6: "#00acc1", 7: "#212121", 8: "#757575",
}
HIDDEN_BG = "#bdbdbd"
REVEALED_BG = "#e0e0e0"
FLAG_FG = "#d32f2f"
MINE_BG = "#e53935"

class MinesweeperGUI:
    def __init__(self, root: tk.Tk, app: App):
        self.root = root
        self.app = app
        self.cell_size = 32
        self.buttons = []
        self._last_version = -1
        self._build_chrome()
        self._build_grid()
        self._poll()

    def _build_chrome(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="难度:").pack(side="left")
        self.diff_var = tk.StringVar(value=self.app.difficulty)
        diff_box = ttk.Combobox(top, textvariable=self.diff_var,
                                values=list(DIFFICULTIES), state="readonly", width=10)
        diff_box.pack(side="left", padx=4)
        diff_box.bind("<<ComboboxSelected>>", lambda e: self._reset())

        ttk.Button(top, text="重开", command=self._reset).pack(side="left", padx=4)

        self.status = ttk.Label(top, text="", font=("TkDefaultFont", 10, "bold"))
        self.status.pack(side="right")

        self.progress = ttk.Progressbar(self.root, orient="horizontal",
                                        mode="determinate", length=400)
        self.progress.pack(fill="x", padx=8, pady=(0, 8))

        hint = ttk.Label(
            self.root,
            text="左键翻开  |  右键插旗  |  HTTP 接口见左上角地址，Agent可随时操作",
            foreground="#666",
        )
        hint.pack(pady=(0, 4))

    def _build_grid(self):
        if hasattr(self, "grid_frame"):
            self.grid_frame.destroy()
        self.grid_frame = ttk.Frame(self.root, padding=8)
        self.grid_frame.pack()

        b = self.app.board
        self.buttons = []
        for r in range(b.rows):
            row_btns = []
            for c in range(b.cols):
                btn = tk.Button(
                    self.grid_frame, width=2, height=1,
                    font=("TkFixedFont", 11, "bold"),
                    relief="raised", borderwidth=1,
                )
                btn.grid(row=r, column=c, padx=1, pady=1)
                btn.bind("<Button-1>", lambda e, r=r, c=c: self._on_left(r, c))
                btn.bind("<Button-3>", lambda e, r=r, c=c: self._on_right(r, c))
                row_btns.append(btn)
            self.buttons.append(row_btns)

    def _reset(self):
        diff = self.diff_var.get()
        self.app.apply_action({"type": "reset", "difficulty": diff})
        self._build_grid()
        self._refresh()

    def _on_left(self, r, c):
        self.app.apply_action({"type": "reveal", "r": r, "c": c})
        self._refresh()

    def _on_right(self, r, c):
        self.app.apply_action({"type": "flag", "r": r, "c": c})
        self._refresh()

    def _refresh(self):
        state = self.app.snapshot()
        self._last_version = self.app.version
        # 棋盘尺寸变了（例如 Agent 通过 HTTP 切了难度）：重建按钮网格
        if (len(self.buttons) != state["rows"]
                or (self.buttons and len(self.buttons[0]) != state["cols"])):
            self._build_grid()
        # 难度下拉框跟随实际难度（HTTP 改难度时 GUI 也要同步）
        if self.diff_var.get() != self.app.difficulty:
            self.diff_var.set(self.app.difficulty)

        over = state["state"] in ("won", "lost")
        for r in range(state["rows"]):
            for c in range(state["cols"]):
                ch = state["grid"][r][c]
                btn = self.buttons[r][c]
                if ch == "#":
                    btn.config(text="", bg=HIDDEN_BG, fg="black",
                               relief="raised",
                               state="disabled" if over else "normal")
                elif ch == "F":
                    btn.config(text="F", bg=HIDDEN_BG, fg=FLAG_FG,
                               relief="raised",
                               state="disabled" if over else "normal")
                elif ch == "M":
                    btn.config(text="*", bg=MINE_BG, fg="white",
                               relief="sunken", state="disabled")
                elif ch == "_":
                    btn.config(text="", bg=REVEALED_BG, fg="black",
                               relief="sunken", state="disabled")
                else:
                    btn.config(text=ch, bg=REVEALED_BG,
                               fg=NUMBER_COLORS.get(int(ch), "black"),
                               relief="sunken", state="disabled")

        self.status.config(
            text=f"状态:{state['state']}  剩余旗:{state['flags_left']}  "
                 f"进度:{state['revealed']}/{state['safe_total']}"
        )
        self.progress["maximum"] = state["safe_total"]
        self.progress["value"] = state["revealed"]

        if state["state"] == "won":
            self.status.config(text=self.status.cget("text") + "  🎉 通关")
        elif state["state"] == "lost":
            self.status.config(text=self.status.cget("text") + "  💥 踩雷")

    def _poll(self):
        # LLM 通过 HTTP 改了棋盘，GUI 线程在这里感知并刷新
        try:
            if self.app.version != self._last_version:
                self._refresh()
        finally:
            self.root.after(100, self._poll)


def main():
    ap = argparse.ArgumentParser(description="扫雷 GUI + LLM HTTP 接口")
    ap.add_argument("--difficulty", "-d", default="easy", choices=list(DIFFICULTIES))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-server", action="store_true", help="只开 GUI，不开 HTTP")
    args = ap.parse_args()

    app = App(args.difficulty)
    if not args.no_server:
        start_http_server(app, args.host, args.port)
        print(f"[http] 接口已启动: http://{args.host}:{args.port}")
        print(f"[http]   GET  /state")
        print(f"[http]   POST /action  {json.dumps({'type':'reveal','r':0,'c':0})}")
        print(f"[http]   POST /reset   {json.dumps({'difficulty':'medium'})}")

    root = tk.Tk()
    if args.no_server:
        root.title("扫雷特供版")
    else:
        root.title(f"扫雷特供版  —  LLM 接口 http://{args.host}:{args.port}")
    MinesweeperGUI(root, app)
    root.mainloop()


if __name__ == "__main__":
    main()
