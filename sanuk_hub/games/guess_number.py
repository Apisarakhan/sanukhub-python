"""เกมที่ 2: ทายตัวเลข 1-20 บอทสุ่มเลขแล้วใบ้ว่ามากไปหรือน้อยไป"""

import random
import tkinter as tk

from sanuk_hub.storage import save_high_score

BG_COLOR = "#0f172a"
CARD_COLOR = "#1e293b"
TEXT_COLOR = "#f8fafc"
FONT_NAME = "Leelawadee UI"


class GuessNumberFrame(tk.Frame):
    """หน้าจอเกมทายตัวเลข 1 ถึง 20"""

    def __init__(self, parent: tk.Widget, on_back) -> None:
        super().__init__(parent, bg=BG_COLOR)
        self.on_back = on_back
        self.secret = random.randint(1, 20)
        self.attempts = 0
        self.wins = 0
        self.finished = False
        self._build_ui()

    def _build_ui(self) -> None:
        # แถบบน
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
            text="🔢 เกมทายตัวเลข (1 - 20)",
            font=(FONT_NAME, 16, "bold"),
            fg="#10b981",
            bg=BG_COLOR,
        ).pack(side="left", padx=20)

        self.score_lbl = tk.Label(
            top,
            text="ทายถูกแล้ว: 0 รอบ",
            font=(FONT_NAME, 12, "bold"),
            fg="#facc15",
            bg=BG_COLOR,
        )
        self.score_lbl.pack(side="right")

        # กล่องข้อความใบ้
        card = tk.Frame(self, bg=CARD_COLOR, padx=24, pady=16)
        card.pack(fill="x", padx=40, pady=8)

        self.hint_lbl = tk.Label(
            card,
            text="บอทคิดเลขไว้ระหว่าง 1 ถึง 20 แล้ว... กดเลขเพื่อทายได้เลย!",
            font=(FONT_NAME, 13, "bold"),
            fg=TEXT_COLOR,
            bg=CARD_COLOR,
        )
        self.hint_lbl.pack(pady=4)

        self.count_lbl = tk.Label(
            card,
            text="จำนวนครั้งที่ทาย: 0 ครั้ง",
            font=(FONT_NAME, 10),
            fg="#94a3b8",
            bg=CARD_COLOR,
        )
        self.count_lbl.pack()

        # ปุ่มตัวเลข 1 ถึง 20 (4 แถว x 5 คอลัมน์) คลิกง่ายไม่ต้องพิมพ์
        grid = tk.Frame(self, bg=BG_COLOR)
        grid.pack(pady=14)

        self.num_buttons: dict[int, tk.Button] = {}
        for num in range(1, 21):
            r, c = divmod(num - 1, 5)
            btn = tk.Button(
                grid,
                text=str(num),
                command=lambda n=num: self.guess(n),
                bg=CARD_COLOR,
                fg=TEXT_COLOR,
                activebackground="#22d3ee",
                activeforeground="#020617",
                relief="flat",
                font=(FONT_NAME, 13, "bold"),
                width=5,
                pady=8,
                cursor="hand2",
            )
            btn.grid(row=r, column=c, padx=6, pady=6)
            self.num_buttons[num] = btn

        # ปุ่มเล่นรอบใหม่
        tk.Button(
            self,
            text="🔄 สุ่มเลขใหม่",
            command=self.new_round,
            bg="#0284c7",
            fg=TEXT_COLOR,
            relief="flat",
            font=(FONT_NAME, 11, "bold"),
            padx=18,
            pady=8,
            cursor="hand2",
        ).pack(pady=6)

    def guess(self, number: int) -> None:
        """ตรวจตัวเลขที่ผู้เล่นเลือกเทียบกับเลขลับ"""
        if self.finished:
            return

        self.attempts += 1
        btn = self.num_buttons[number]
        self.count_lbl.configure(text=f"จำนวนครั้งที่ทาย: {self.attempts} ครั้ง")

        if number == self.secret:
            self.finished = True
            self.wins += 1
            best, is_new = save_high_score("guess", self.wins)
            btn.configure(bg="#10b981", fg="#020617", state="disabled")
            msg = f"🎉 ถูกต้อง! เลขคือ {self.secret} (ทายไป {self.attempts} ครั้ง)"
            if is_new:
                msg += f" | สถิติใหม่ {best} รอบ!"
            self.hint_lbl.configure(text=msg, fg="#10b981")
            self.score_lbl.configure(text=f"ทายถูกแล้ว: {self.wins} รอบ")
        elif number < self.secret:
            btn.configure(bg="#334155", fg="#64748b", state="disabled")
            self.hint_lbl.configure(text=f"⬆️ {number} น้อยไป! ลองเลขที่มากกว่านี้", fg="#38bdf8")
        else:
            btn.configure(bg="#334155", fg="#64748b", state="disabled")
            self.hint_lbl.configure(text=f"⬇️ {number} มากไป! ลองเลขที่น้อยกว่านี้", fg="#fb923c")

    def new_round(self) -> None:
        """สุ่มเลขใหม่และปลดล็อกปุ่มตัวเลขทั้งหมด"""
        self.secret = random.randint(1, 20)
        self.attempts = 0
        self.finished = False
        self.hint_lbl.configure(
            text="บอทสุ่มเลขใหม่ระหว่าง 1 ถึง 20 แล้ว... ทายเลย!",
            fg=TEXT_COLOR,
        )
        self.count_lbl.configure(text="จำนวนครั้งที่ทาย: 0 ครั้ง")
        for btn in self.num_buttons.values():
            btn.configure(bg=CARD_COLOR, fg=TEXT_COLOR, state="normal")
