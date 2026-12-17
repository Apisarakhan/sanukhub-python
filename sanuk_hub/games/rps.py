"""เกมที่ 1: เป่ายิงฉุบ (ค้อน-กรรไกร-กระดาษ) เล่นง่าย คลิกปุ่มเดียวรู้ผลทันที"""

import random
import tkinter as tk

from sanuk_hub.storage import save_high_score

BG_COLOR = "#0f172a"
CARD_COLOR = "#1e293b"
TEXT_COLOR = "#f8fafc"
FONT_NAME = "Leelawadee UI"

# รายการตัวเลือกและสัญลักษณ์
CHOICES = ["ค้อน", "กรรไกร", "กระดาษ"]
ICONS = {"ค้อน": "✊", "กรรไกร": "✌️", "กระดาษ": "✋"}


def check_winner(player: str, bot: str) -> str:
    """ตรวจสอบผลแพ้ชนะ: คืนค่า 'ชนะ', 'แพ้' หรือ 'เสมอ'"""
    if player == bot:
        return "เสมอ"
    win_cases = {
        ("ค้อน", "กรรไกร"),
        ("กรรไกร", "กระดาษ"),
        ("กระดาษ", "ค้อน"),
    }
    if (player, bot) in win_cases:
        return "ชนะ"
    return "แพ้"


class RockPaperScissorsFrame(tk.Frame):
    """หน้าจอเกมเป่ายิงฉุบ"""

    def __init__(self, parent: tk.Widget, on_back) -> None:
        super().__init__(parent, bg=BG_COLOR)
        self.on_back = on_back
        self.win_score = 0
        self.lose_score = 0
        self._build_ui()

    def _build_ui(self) -> None:
        # แถบบน: ปุ่มกลับและชื่อเกม
        top = tk.Frame(self, bg=BG_COLOR)
        top.pack(fill="x", padx=20, pady=15)

        tk.Button(
            top,
            text="← กลับหน้าหลัก",
            command=self.on_back,
            bg=CARD_COLOR,
            fg=TEXT_COLOR,
            relief="flat",
            font=(FONT_NAME, 10, "bold"),
            padx=12,
            pady=5,
            cursor="hand2",
        ).pack(side="left")

        tk.Label(
            top,
            text="✊ เกมเป่ายิงฉุบ",
            font=(FONT_NAME, 16, "bold"),
            fg="#22d3ee",
            bg=BG_COLOR,
        ).pack(side="left", padx=20)

        self.score_lbl = tk.Label(
            top,
            text="ชนะ: 0 | แพ้: 0",
            font=(FONT_NAME, 12, "bold"),
            fg="#facc15",
            bg=BG_COLOR,
        )
        self.score_lbl.pack(side="right")

        # กล่องแสดงผลการดวลระหว่างผู้เล่นกับบอท
        box = tk.Frame(self, bg=CARD_COLOR, padx=30, pady=25)
        box.pack(fill="x", padx=40, pady=15)

        self.vs_lbl = tk.Label(
            box,
            text="คุณ  ❔   VS   ❔  บอท",
            font=(FONT_NAME, 22, "bold"),
            fg=TEXT_COLOR,
            bg=CARD_COLOR,
        )
        self.vs_lbl.pack(pady=10)

        self.result_lbl = tk.Label(
            box,
            text="เลือก ค้อน กรรไกร หรือ กระดาษ ด้านล่างได้เลย!",
            font=(FONT_NAME, 13, "bold"),
            fg="#94a3b8",
            bg=CARD_COLOR,
        )
        self.result_lbl.pack(pady=8)

        # ปุ่มเลือก 3 ปุ่มใหญ่
        btn_row = tk.Frame(self, bg=BG_COLOR)
        btn_row.pack(pady=20)

        colors = {"ค้อน": "#0284c7", "กรรไกร": "#7c3aed", "กระดาษ": "#059669"}
        for name in CHOICES:
            tk.Button(
                btn_row,
                text=f"{ICONS[name]}\n{name}",
                command=lambda n=name: self.play(n),
                bg=colors[name],
                fg=TEXT_COLOR,
                relief="flat",
                font=(FONT_NAME, 14, "bold"),
                width=10,
                pady=14,
                cursor="hand2",
            ).pack(side="left", padx=12)

        # ปุ่มเริ่มนับคะแนนใหม่
        tk.Button(
            self,
            text="🔄 รีเซ็ตคะแนน",
            command=self.reset_game,
            bg=CARD_COLOR,
            fg=TEXT_COLOR,
            relief="flat",
            font=(FONT_NAME, 10, "bold"),
            padx=16,
            pady=6,
            cursor="hand2",
        ).pack(pady=10)

    def play(self, player_choice: str) -> None:
        """เล่น 1 รอบ: สุ่มฝั่งบอท ตัดสินผล และอัปเดตคะแนน"""
        bot_choice = random.choice(CHOICES)
        outcome = check_winner(player_choice, bot_choice)

        self.vs_lbl.configure(
            text=f"คุณ {ICONS[player_choice]} ({player_choice})   VS   ({bot_choice}) {ICONS[bot_choice]} บอท"
        )

        if outcome == "ชนะ":
            self.win_score += 1
            best, is_new = save_high_score("rps", self.win_score)
            msg = "🎉 คุณชนะรอบนี้!"
            if is_new:
                msg += f" (สถิติสูงสุดใหม่: {best} ครั้ง)"
            self.result_lbl.configure(text=msg, fg="#10b981")
        elif outcome == "แพ้":
            self.lose_score += 1
            self.result_lbl.configure(text="😅 บอทชนะรอบนี้ ลองใหม่อีกที!", fg="#f43f5e")
        else:
            self.result_lbl.configure(text="🤝 เสมอกัน! ออกเหมือนกันเป๊ะ", fg="#facc15")

        self.score_lbl.configure(text=f"ชนะ: {self.win_score} | แพ้: {self.lose_score}")

    def reset_game(self) -> None:
        """ล้างคะแนนเริ่มรอบใหม่"""
        self.win_score = 0
        self.lose_score = 0
        self.score_lbl.configure(text="ชนะ: 0 | แพ้: 0")
        self.vs_lbl.configure(text="คุณ  ❔   VS   ❔  บอท")
        self.result_lbl.configure(
            text="เลือก ค้อน กรรไกร หรือ กระดาษ ด้านล่างได้เลย!",
            fg="#94a3b8",
        )
