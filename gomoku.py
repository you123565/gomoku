import tkinter as tk
from tkinter import messagebox, ttk, simpledialog
import random
import math
import socket
import threading
import queue

# ------------------------------ 积分规则 ------------------------------
WIN_SCORE = 3
LOSE_SCORE = -1
DRAW_SCORE = 1

class Gomoku:
    def __init__(self, root):
        self.root = root
        self.root.title("五子棋 - 人机/网络对战")
        self.board_size = 15
        self.cell_size = 40
        self.margin = 40
        self.canvas_size = self.margin * 2 + self.cell_size * (self.board_size - 1)

        # 游戏状态
        self.board = [[0] * self.board_size for _ in range(self.board_size)]
        self.current_player = 1
        self.game_mode = "pve"
        self.game_over = False
        self.move_history = []
        self.move_count = 0

        self.player_color = 1
        self.ai_color = 2
        self.ai_difficulty = "medium"

        self.scores = {"player": 0, "ai": 0}

        # 网络相关
        self.network_queue = queue.Queue()
        self.sock = None
        self.conn = None
        self.is_host = False
        self.network_thread = None
        self.local_ip = self.get_local_ip()
        self.local_port = 0

        self.create_widgets()
        self.draw_board()
        self.update_status()
        if self.game_mode == "pve" and self.ai_color == 1:
            self.root.after(200, self.ai_move)

    # ====================== 工具：获取本机IP ======================
    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"

    # ====================== UI 搭建 ======================
    def create_widgets(self):
        self.canvas = tk.Canvas(self.root, width=self.canvas_size, height=self.canvas_size, bg="#DEB887")
        self.canvas.pack(side=tk.LEFT)
        self.canvas.bind("<Button-1>", self.on_click)

        frame = tk.Frame(self.root)
        frame.pack(side=tk.RIGHT, padx=20, pady=20, fill=tk.Y)

        tk.Label(frame, text="游戏模式", font=("Arial", 14)).pack(pady=5)
        self.mode_var = tk.StringVar(value="pve")
        for text, val in [("双人对战", "pvp"), ("人机对战", "pve"), ("网络对战", "network")]:
            tk.Radiobutton(frame, text=text, variable=self.mode_var, value=val, command=self.switch_mode).pack(anchor=tk.W)

        tk.Label(frame, text="玩家颜色", font=("Arial", 14)).pack(pady=(15,5))
        self.color_var = tk.IntVar(value=1)
        tk.Radiobutton(frame, text="执黑（先手）", variable=self.color_var, value=1, command=self.switch_color).pack(anchor=tk.W)
        tk.Radiobutton(frame, text="执白（后手）", variable=self.color_var, value=2, command=self.switch_color).pack(anchor=tk.W)

        tk.Label(frame, text="AI难度", font=("Arial", 14)).pack(pady=(15,5))
        self.diff_var = tk.StringVar(value="中等")
        diff_menu = ttk.Combobox(frame, textvariable=self.diff_var, values=["简单", "中等", "困难"], state="readonly")
        diff_menu.pack()
        diff_menu.bind("<<ComboboxSelected>>", self.change_difficulty)

        # 网络模式按钮
        self.network_frame = tk.Frame(frame)
        self.network_frame.pack(pady=10)
        tk.Button(self.network_frame, text="创建房间", command=self.create_room).pack(side=tk.LEFT, padx=5)
        tk.Button(self.network_frame, text="加入房间", command=self.join_room).pack(side=tk.LEFT, padx=5)

        tk.Label(frame, text="积分榜", font=("Arial", 14)).pack(pady=(20,5))
        self.score_label = tk.Label(frame, text=self.get_score_text(), font=("Arial", 12))
        self.score_label.pack()

        self.status_label = tk.Label(frame, text="", font=("Arial", 12))
        self.status_label.pack(pady=10)

        self.restart_btn = tk.Button(frame, text="重新开始", command=self.restart_game)
        self.restart_btn.pack(pady=5)
        tk.Button(frame, text="悔棋", command=self.undo_move).pack(pady=5)
        tk.Button(frame, text="退出", command=self.root.quit).pack(pady=20)

        self.toggle_network_controls()

    def toggle_network_controls(self):
        if self.game_mode == "network":
            self.network_frame.pack(pady=10)
        else:
            self.network_frame.pack_forget()

    def get_score_text(self):
        return f"玩家: {self.scores['player']} 分\nAI: {self.scores['ai']} 分"

    def draw_board(self):
        self.canvas.delete("all")
        for i in range(self.board_size):
            x1, y1 = self.margin, self.margin + i * self.cell_size
            x2, y2 = self.margin + (self.board_size - 1) * self.cell_size, y1
            self.canvas.create_line(x1, y1, x2, y2, fill="black")
        for j in range(self.board_size):
            x1, y1 = self.margin + j * self.cell_size, self.margin
            x2, y2 = x1, self.margin + (self.board_size - 1) * self.cell_size
            self.canvas.create_line(x1, y1, x2, y2, fill="black")
        star_pts = [(3,3),(3,7),(3,11),(7,3),(7,7),(7,11),(11,3),(11,7),(11,11)]
        for r,c in star_pts:
            x, y = self.margin + c * self.cell_size, self.margin + r * self.cell_size
            self.canvas.create_oval(x-4, y-4, x+4, y+4, fill="black")
        for r in range(self.board_size):
            for c in range(self.board_size):
                if self.board[r][c] != 0:
                    self.draw_piece(r, c, self.board[r][c])

    def draw_piece(self, r, c, player):
        x = self.margin + c * self.cell_size
        y = self.margin + r * self.cell_size
        color = "black" if player == 1 else "white"
        self.canvas.create_oval(x-16, y-16, x+16, y+16, fill=color, outline="black")

    def update_status(self):
        if self.game_over:
            return
        turn = "黑棋" if self.current_player == 1 else "白棋"
        if self.game_mode == "network":
            my_color = "黑棋" if self.player_color == 1 else "白棋"
            self.status_label.config(text=f"你执{my_color} | 当前: {turn}回合")
        else:
            self.status_label.config(text=f"当前: {turn}回合")

    def switch_mode(self):
        self.close_network()
        self.game_mode = self.mode_var.get()
        self.toggle_network_controls()
        self.restart_game()

    def switch_color(self):
        if self.game_mode == "pve":
            self.player_color = self.color_var.get()
            self.ai_color = 3 - self.player_color
            self.restart_game()

    def change_difficulty(self, event=None):
        mapping = {"简单": "easy", "中等": "medium", "困难": "hard"}
        self.ai_difficulty = mapping.get(self.diff_var.get(), "medium")

    # ====================== 游戏操作 ======================
    def on_click(self, event):
        if self.game_over:
            return
        if self.game_mode == "pve" and self.current_player != self.player_color:
            return
        if self.game_mode == "network" and self.current_player != self.player_color:
            return

        col = round((event.x - self.margin) / self.cell_size)
        row = round((event.y - self.margin) / self.cell_size)
        if 0 <= row < self.board_size and 0 <= col < self.board_size:
            if self.board[row][col] == 0:
                self.place_piece(row, col)
                if self.game_mode == "network":
                    self.send_move(row, col)

    def place_piece(self, row, col):
        player = self.current_player
        self.board[row][col] = player
        self.move_history.append((row, col, player))
        self.move_count += 1
        self.draw_piece(row, col, player)

        if self.check_win(row, col, player):
            self.game_over = True
            if self.game_mode == "network":
                if player == self.player_color:
                    msg = "你胜利了！"
                else:
                    msg = "你失败了！"
                self.restart_btn.config(text="再来一局", command=self.request_restart)
            else:
                winner_name = "黑棋" if player == 1 else "白棋"
                msg = f"{winner_name} 获胜！"
            self.status_label.config(text=msg)
            self.update_scores(winner=player)
            messagebox.showinfo("游戏结束", msg)
            return

        if self.move_count == self.board_size * self.board_size:
            self.game_over = True
            msg = "平局！"
            self.status_label.config(text=msg)
            self.update_scores(winner=0)
            if self.game_mode == "network":
                self.restart_btn.config(text="再来一局", command=self.request_restart)
            messagebox.showinfo("游戏结束", msg)
            return

        self.current_player = 3 - player
        self.update_status()

        if self.game_mode == "pve" and self.current_player == self.ai_color:
            self.root.after(50, self.ai_move)

    def check_win(self, row, col, player):
        dirs = [(0,1),(1,0),(1,1),(1,-1)]
        for dr, dc in dirs:
            cnt = 1
            r, c = row+dr, col+dc
            while 0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == player:
                cnt += 1; r += dr; c += dc
            r, c = row-dr, col-dc
            while 0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == player:
                cnt += 1; r -= dr; c -= dc
            if cnt >= 5:
                return True
        return False

    def update_scores(self, winner):
        if self.game_mode != "pve":
            return
        if winner == self.player_color:
            self.scores["player"] += WIN_SCORE
            self.scores["ai"] += LOSE_SCORE
        elif winner == self.ai_color:
            self.scores["player"] += LOSE_SCORE
            self.scores["ai"] += WIN_SCORE
        elif winner == 0:
            self.scores["player"] += DRAW_SCORE
            self.scores["ai"] += DRAW_SCORE
        self.score_label.config(text=self.get_score_text())

    def undo_move(self):
        if not self.move_history or self.game_mode == "network":
            return
        if self.game_mode == "pvp":
            self._pop_one_move()
            return
        if self.current_player == self.ai_color:
            if self.move_history[-1][2] == self.player_color:
                self._pop_one_move()
        else:
            if len(self.move_history) >= 2:
                if self.move_history[-1][2] == self.ai_color:
                    self._pop_one_move()
                if self.move_history and self.move_history[-1][2] == self.player_color:
                    self._pop_one_move()
        self.current_player = self.player_color
        self.game_over = False
        self.update_status()
        self.draw_board()

    def _pop_one_move(self):
        r, c, _ = self.move_history.pop()
        self.board[r][c] = 0
        self.move_count -= 1

    def restart_game(self):
        self.board = [[0]*self.board_size for _ in range(self.board_size)]
        self.current_player = 1
        self.game_over = False
        self.move_history.clear()
        self.move_count = 0
        self.draw_board()
        self.update_status()
        if self.game_mode == "network":
            self.restart_btn.config(text="重新开始", command=self.restart_game)

    def request_restart(self):
        """网络模式中点击再来一局，发送请求给对方并本地重置"""
        if self.conn:
            try:
                self.conn.sendall(b"RESTART\n")
            except:
                self.close_network()
        self.restart_game()

    # ====================== AI 部分 ======================
    def candidate_moves(self, radius=1):
        moves = []
        for r in range(self.board_size):
            for c in range(self.board_size):
                if self.board[r][c] == 0 and any(
                    0 <= r+dr < self.board_size and 0 <= c+dc < self.board_size and self.board[r+dr][c+dc] != 0
                    for dr in range(-radius, radius+1) for dc in range(-radius, radius+1)
                    if not (dr == 0 and dc == 0)):
                    moves.append((r, c))
        if not moves:
            center = self.board_size // 2
            if self.board[center][center] == 0:
                moves.append((center, center))
        return moves

    def find_urgent_defense(self, player):
        opponent = 3 - player
        urgent = []
        dirs = [(0,1),(1,0),(1,1),(1,-1)]
        for r in range(self.board_size):
            for c in range(self.board_size):
                if self.board[r][c] == opponent:
                    for dr, dc in dirs:
                        if 0<=r-dr<self.board_size and 0<=c-dc<self.board_size and self.board[r-dr][c-dc]==opponent:
                            continue
                        cnt = 1
                        rr, cc = r+dr, c+dc
                        while 0<=rr<self.board_size and 0<=cc<self.board_size and self.board[rr][cc]==opponent:
                            cnt += 1; rr += dr; cc += dc
                        left_r, left_c = r-dr, c-dc
                        right_r, right_c = rr, cc
                        if cnt >= 4:
                            if 0<=left_r<self.board_size and 0<=left_c<self.board_size and self.board[left_r][left_c]==0:
                                urgent.append((left_r, left_c))
                            if 0<=right_r<self.board_size and 0<=right_c<self.board_size and self.board[right_r][right_c]==0:
                                urgent.append((right_r, right_c))
        return urgent

    def evaluate_line(self, row, col, dr, dc, player):
        opponent = 3 - player
        cnt = 1
        r, c = row+dr, col+dc
        while 0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == player:
            cnt += 1; r += dr; c += dc
        right_open = (0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == 0)
        r, c = row-dr, col-dc
        while 0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == player:
            cnt += 1; r -= dr; c -= dc
        left_open = (0 <= r < self.board_size and 0 <= c < self.board_size and self.board[r][c] == 0)
        open_ends = (1 if left_open else 0) + (1 if right_open else 0)

        if cnt >= 5: return 100000
        elif cnt == 4: return 50000 if open_ends == 2 else 10000
        elif cnt == 3: return 5000 if open_ends == 2 else 800
        elif cnt == 2: return 500 if open_ends == 2 else 100
        elif cnt == 1: return 50 if open_ends == 2 else 10
        return 0

    def evaluate_board(self, player):
        opponent = 3 - player
        score = 0
        dirs = [(0,1),(1,0),(1,1),(1,-1)]
        for r in range(self.board_size):
            for c in range(self.board_size):
                if self.board[r][c] == 0: continue
                cur = self.board[r][c]
                for dr, dc in dirs:
                    if 0 <= r-dr < self.board_size and 0 <= c-dc < self.board_size and self.board[r-dr][c-dc] == cur:
                        continue
                    val = self.evaluate_line(r, c, dr, dc, cur)
                    if cur == player:
                        score += val
                    else:
                        score -= val * 1.05
        return score

    def ai_move(self):
        if self.game_over or self.current_player != self.ai_color:
            return
        urgent = self.find_urgent_defense(self.ai_color)
        if urgent:
            move = urgent[0]
        else:
            if self.ai_difficulty == "easy":
                move = self.ai_easy()
            elif self.ai_difficulty == "medium":
                move = self.ai_medium()
            else:
                move = self.ai_hard()
        if move:
            self.place_piece(move[0], move[1])

    def ai_easy(self):
        moves = self.candidate_moves(radius=1)
        if not moves: return None
        best_score = -1
        best_move = random.choice(moves)
        for r, c in moves:
            atk = self.evaluate_line(r, c, 0, 1, self.ai_color)
            dfs = self.evaluate_line(r, c, 0, 1, self.player_color)
            score = atk * 1.2 + dfs
            if score > best_score:
                best_score = score
                best_move = (r, c)
        return best_move

    def ai_medium(self):
        candidates = self.candidate_moves(radius=2)[:20]
        if not candidates: return None
        best_score = -math.inf
        best_move = candidates[0]
        for move in candidates:
            r, c = move
            self.board[r][c] = self.ai_color
            if self.check_win(r, c, self.ai_color):
                self.board[r][c] = 0
                return move
            opp_best = math.inf
            opp_moves = self.candidate_moves(radius=2)[:15]
            for opp in opp_moves:
                if self.board[opp[0]][opp[1]] != 0: continue
                self.board[opp[0]][opp[1]] = self.player_color
                score = self.evaluate_board(self.ai_color)
                self.board[opp[0]][opp[1]] = 0
                if score < opp_best:
                    opp_best = score
            self.board[r][c] = 0
            if opp_best > best_score:
                best_score = opp_best
                best_move = move
        return best_move

    def ai_hard(self):
        self.history = {}
        best_move = None
        best_val = -math.inf
        candidates = self.candidate_moves(radius=2)
        if not candidates: return None
        center = self.board_size // 2
        candidates.sort(key=lambda m: (self.history.get(m, 0), -abs(m[0]-center)-abs(m[1]-center)), reverse=True)
        candidates = candidates[:20]

        for move in candidates:
            r, c = move
            self.board[r][c] = self.ai_color
            if self.check_win(r, c, self.ai_color):
                self.board[r][c] = 0
                return move
            val = self._alpha_beta(3, -math.inf, math.inf, False)
            self.board[r][c] = 0
            if val > best_val:
                best_val = val
                best_move = move
        return best_move

    def _alpha_beta(self, depth, alpha, beta, maximizing):
        if depth == 0:
            return self.evaluate_board(self.ai_color)

        moves = self.candidate_moves(radius=2)
        center = self.board_size // 2
        moves.sort(key=lambda m: (self.history.get(m, 0), -abs(m[0]-center)-abs(m[1]-center)), reverse=True)
        moves = moves[:20]

        if maximizing:
            max_eval = -math.inf
            for move in moves:
                r, c = move
                self.board[r][c] = self.ai_color
                if self.check_win(r, c, self.ai_color):
                    self.board[r][c] = 0
                    return 99999
                eval = self._alpha_beta(depth-1, alpha, beta, False)
                self.board[r][c] = 0
                max_eval = max(max_eval, eval)
                alpha = max(alpha, eval)
                if beta <= alpha:
                    break
            return max_eval
        else:
            min_eval = math.inf
            for move in moves:
                r, c = move
                self.board[r][c] = self.player_color
                if self.check_win(r, c, self.player_color):
                    self.board[r][c] = 0
                    return -99999
                eval = self._alpha_beta(depth-1, alpha, beta, True)
                self.board[r][c] = 0
                min_eval = min(min_eval, eval)
                beta = min(beta, eval)
                if beta <= alpha:
                    break
            return min_eval

    # ====================== 网络对战（手动IP直连） ======================
    def create_room(self):
        self.close_network()
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(("", 0))  # 系统分配端口
            self.sock.listen(1)
            self.local_port = self.sock.getsockname()[1]
            self.is_host = True
            self.game_mode = "network"
            self.mode_var.set("network")
            self.toggle_network_controls()
            self.player_color = self.color_var.get()  # 主机颜色自选
            self.restart_game()
            # 显示本机IP和端口供对方连接
            self.status_label.config(text=f"房间已创建！请告知对方连接 {self.local_ip}:{self.local_port}")
            self.network_thread = threading.Thread(target=self.accept_client, daemon=True)
            self.network_thread.start()
            self.root.after(100, self.poll_network_queue)
        except Exception as e:
            messagebox.showerror("错误", f"无法创建房间：{e}")

    def join_room(self):
        self.close_network()
        # 弹出对话框询问主机IP和端口
        address = simpledialog.askstring("加入房间", "请输入主机地址 (IP:端口)：")
        if not address:
            return
        try:
            host, port_str = address.rsplit(":", 1)
            port = int(port_str)
        except:
            messagebox.showerror("格式错误", "地址格式应为 IP:端口，例如 192.168.1.5:8888")
            return

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, port))
            self.conn = self.sock
            self.is_host = False
            self.game_mode = "network"
            self.mode_var.set("network")
            self.toggle_network_controls()
            self.restart_game()
            self.status_label.config(text="已连接，等待对手设定...")
            self.update_status()
            self.network_thread = threading.Thread(target=self.receive_data, daemon=True)
            self.network_thread.start()
            self.root.after(100, self.poll_network_queue)
        except Exception as e:
            messagebox.showerror("连接错误", f"无法连接到 {host}:{port}：{e}")
            self.close_network()

    def accept_client(self):
        try:
            self.conn, addr = self.sock.accept()
            self.network_queue.put(("connected", addr))
            self.is_host = False
        except:
            return

    def on_network_connected(self):
        self.player_color = self.color_var.get()
        self.current_player = 1
        self.game_over = False
        self.status_label.config(text="对手已连接，游戏开始！")
        self.update_status()
        # 将自己的颜色告知对方
        self.conn.sendall(f"COLOR:{self.player_color}\n".encode())
        self.network_thread = threading.Thread(target=self.receive_data, daemon=True)
        self.network_thread.start()

    def send_move(self, row, col):
        if self.conn:
            try:
                self.conn.sendall(f"{row},{col}\n".encode())
            except:
                self.close_network()

    def receive_data(self):
        buf = ""
        try:
            while True:
                data = self.conn.recv(1024)
                if not data:
                    break
                buf += data.decode()
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if line.startswith("COLOR:"):
                        host_color = int(line.split(":")[1])
                        self.player_color = 3 - host_color
                        self.current_player = 1
                        self.status_label.config(text="游戏开始！")
                        self.update_status()
                    elif line == "RESTART":
                        self.restart_game()
                        self.status_label.config(text="对方发起了新一局，游戏开始！")
                    elif line:
                        self.network_queue.put(("move", line))
        except:
            self.network_queue.put(("disconnected", None))

    def poll_network_queue(self):
        try:
            while True:
                msg = self.network_queue.get_nowait()
                if msg[0] == "move":
                    if not self.game_over:
                        coords = msg[1].split(",")
                        if len(coords) == 2:
                            row, col = int(coords[0]), int(coords[1])
                            if 0 <= row < self.board_size and 0 <= col < self.board_size and self.board[row][col] == 0:
                                self.place_piece(row, col)
                elif msg[0] == "connected":
                    self.on_network_connected()
                elif msg[0] == "disconnected":
                    self.status_label.config(text="对手断开连接")
                    self.close_network()
                elif msg[0] == "error":
                    messagebox.showerror("连接错误", msg[1])
                    self.close_network()
        except queue.Empty:
            pass
        # 网络模式始终轮询，保证能收到 RESTART 等消息
        if self.game_mode == "network":
            self.root.after(200, self.poll_network_queue)

    def close_network(self):
        if self.conn:
            try: self.conn.close()
            except: pass
        if self.sock and self.sock != self.conn:
            try: self.sock.close()
            except: pass
        self.conn = None
        self.sock = None
        self.is_host = False
        self.network_queue.queue.clear()

    def on_closing(self):
        self.close_network()
        self.root.destroy()

# ------------------------------ 启动 ------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    game = Gomoku(root)
    root.protocol("WM_DELETE_WINDOW", game.on_closing)
    root.mainloop()