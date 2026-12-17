"""เกมที่ 3: ควิซความรู้รอบตัว (อ่านคำถามจากไฟล์ quiz_th.txt ไม่มีจับเวลา เล่นสบาย)"""

import random
import tkinter as tk

from sanuk_hub.storage import load_quiz_questions, save_high_score

BG_COLOR = "#0f172a"
CARD_COLOR = "#1e293b"
TEXT_COLOR = "#f8fafc"
FONT_NAME = "Leelawadee UI"


class SimpleQuizFrame(tk.Frame):
    """หน้าจอเกมควิซความรู้รอบตัวภาษาไทย"""

    def __init__(self, parent: tk.Widget, on_back) -> None:
        super().__init__(parent, bg=BG_COLOR)
        self.on_back = on_back
        self.all_questions = load_quiz_questions()
        self.questions: list[dict] = []
        self.index = 0
        self.score = 0
        self.answered = False
        self._build_ui()
        self.start_quiz()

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
            text="❓ ควิซความรู้รอบตัว",
            font=(FONT_NAME, 16, "bold"),
            fg="#a855f7",
            bg=BG_COLOR,
        ).pack(side="left", padx=20)

        self.score_lbl = tk.Label(
            top,
            text="คะแนน: 0",
            font=(FONT_NAME, 12, "bold"),
            fg="#facc15",
            bg=BG_COLOR,
        )
        self.score_lbl.pack(side="right")

        # กล่องคำถาม
        q_box = tk.Frame(self, bg=CARD_COLOR, padx=24, pady=20)
        q_box.pack(fill="x", padx=36, pady=10)

        self.progress_lbl = tk.Label(
            q_box,
            text="ข้อที่ 1 / 5",
            font=(FONT_NAME, 10, "bold"),
            fg="#22d3ee",
            bg=CARD_COLOR,
        )
        self.progress_lbl.pack(anchor="w")

        self.question_lbl = tk.Label(
            q_box,
            text="",
            font=(FONT_NAME, 15, "bold"),
            fg=TEXT_COLOR,
            bg=CARD_COLOR,
            wraplength=740,
            justify="left",
        )
        self.question_lbl.pack(anchor="w", pady=(8, 4))

        # ปุ่มตัวเลือก 4 ข้อ (จัดแบบ 2x2)
        grid = tk.Frame(self, bg=BG_COLOR)
        grid.pack(fill="x", padx=36, pady=10)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self.choice_btns: list[tk.Button] = []
        for i in range(4):
            r, c = divmod(i, 2)
            btn = tk.Button(
                grid,
                text="-",
                command=lambda idx=i: self.choose(idx),
                bg=CARD_COLOR,
                fg=TEXT_COLOR,
                activebackground="#22d3ee",
                activeforeground="#020617",
                relief="flat",
                font=(FONT_NAME, 12, "bold"),
                pady=14,
                padx=12,
                wraplength=330,
                cursor="hand2",
            )
            btn.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
            self.choice_btns.append(btn)

        self.feedback_lbl = tk.Label(
            self,
            text="เลือกคำตอบที่ถูกต้องได้เลย (ไม่มีจับเวลา)",
            font=(FONT_NAME, 11, "bold"),
            fg="#94a3b8",
            bg=BG_COLOR,
        )
        self.feedback_lbl.pack(pady=6)

        # ปุ่มควบคุมล่าง
        bottom = tk.Frame(self, bg=BG_COLOR)
        bottom.pack(pady=8)

        self.next_btn = tk.Button(
            bottom,
            text="ข้อถัดไป →",
            command=self.next_question,
            bg="#0284c7",
            fg=TEXT_COLOR,
            relief="flat",
            font=(FONT_NAME, 11, "bold"),
            padx=18,
            pady=8,
            cursor="hand2",
        )
        self.next_btn.pack(side="left", padx=8)

        tk.Button(
            bottom,
            text="🔄 เริ่มใหม่",
            command=self.start_quiz,
            bg="#0f766e",
            fg=TEXT_COLOR,
            relief="flat",
            font=(FONT_NAME, 11, "bold"),
            padx=16,
            pady=8,
            cursor="hand2",
        ).pack(side="left", padx=8)

    def start_quiz(self) -> None:
        """สุ่มคำถามมาเล่นรอบละ 5 ข้อ"""
        pool = list(self.all_questions)
        random.shuffle(pool)
        self.questions = pool[: min(5, len(pool))]
        self.index = 0
        self.score = 0
        self.score_lbl.configure(text="คะแนน: 0")
        self.show_question()

    def show_question(self) -> None:
        """แสดงคำถามข้อปัจจุบันบนหน้าจอ"""
        if not self.questions:
            self.question_lbl.configure(text="ไม่พบคำถามในไฟล์ quiz_th.txt")
            return

        if self.index >= len(self.questions):
            best, is_new = save_high_score("quiz", self.score)
            rec = f"🏆 สถิติใหม่ {best} ข้อ!" if is_new else f"สถิติสูงสุด: {best} ข้อ"
            self.progress_lbl.configure(text="สรุปคะแนน")
            self.question_lbl.configure(
                text=f"จบเกมแล้ว! คุณตอบถูก {self.score} จาก {len(self.questions)} ข้อ ({rec})"
            )
            self.feedback_lbl.configure(text="กด 'เริ่มใหม่' เพื่อเล่นคำถามชุดต่อไป", fg="#22d3ee")
            for btn in self.choice_btns:
                btn.configure(text="-", state="disabled", bg="#162033", fg="#64748b")
            self.next_btn.configure(state="disabled", bg="#334155")
            return

        q = self.questions[self.index]
        self.answered = False
        self.progress_lbl.configure(text=f"ข้อที่ {self.index + 1} / {len(self.questions)}")
        self.question_lbl.configure(text=q["question"])
        self.feedback_lbl.configure(text="เลือกคำตอบที่ถูกต้องได้เลย (ไม่มีจับเวลา)", fg="#94a3b8")
        self.next_btn.configure(state="normal", bg="#0284c7")

        for i, btn in enumerate(self.choice_btns):
            btn.configure(
                text=f"{i + 1}. {q['choices'][i]}",
                bg=CARD_COLOR,
                fg=TEXT_COLOR,
                state="normal",
            )

    def choose(self, choice_idx: int) -> None:
        """ตรวจคำตอบที่ผู้เล่นกดเลือก"""
        if self.answered or self.index >= len(self.questions):
            return
        self.answered = True
        correct_idx = self.questions[self.index]["answer"]

        for i, btn in enumerate(self.choice_btns):
            if i == correct_idx:
                btn.configure(bg="#10b981", fg="#020617")
            elif i == choice_idx:
                btn.configure(bg="#f43f5e", fg=TEXT_COLOR)

        if choice_idx == correct_idx:
            self.score += 1
            self.score_lbl.configure(text=f"คะแนน: {self.score}")
            self.feedback_lbl.configure(text="✅ ถูกต้อง! เก่งมากครับ", fg="#10b981")
        else:
            self.feedback_lbl.configure(
                text=f"❌ ยังไม่ถูก คำตอบที่ถูกคือข้อ {correct_idx + 1}",
                fg="#f43f5e",
            )

    def next_question(self) -> None:
        """เลื่อนไปข้อถัดไป"""
        self.index += 1
        self.show_question()
