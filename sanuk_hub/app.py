"""หน้าต่างเมนูหลักของ Sanuk Hub: รวม 3 เกมง่ายๆ ภาษาไทยในหน้าต่างเดียว"""

import tkinter as tk
from tkinter import messagebox

from sanuk_hub.games.guess_number import GuessNumberFrame
from sanuk_hub.games.rps import RockPaperScissorsFrame
from sanuk_hub.games.simple_quiz import SimpleQuizFrame
from sanuk_hub.storage import load_scores

BG_DARK = "#0b1120"
CARD_BG = "#1e293b"
TEXT_LIGHT = "#f8fafc"
TEXT_MUTED = "#94a3b8"
FONT_NAME = "Leelawadee UI"


class SanukHubApp:
    """คลาสหลักสำหรับแสดงเมนูและสลับหน้าจอเกม"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("SANUK HUB // ศูนย์รวมมินิเกมอย่างง่าย")
        self.root.geometry("860x560")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(False, False)

        self.active_page: tk.Widget | None = None
        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill="both", expand=True)

        self.show_home()

    def _clear_page(self) -> None:
        """ลบหน้าจอเดิมก่อนเปิดหน้าใหม่"""
        if self.active_page is not None:
            self.active_page.destroy()
            self.active_page = None

    def show_home(self) -> None:
        """แสดงหน้าเมนูหลักพร้อมการ์ดเลือกเกม 3 เกม"""
        self._clear_page()

        home = tk.Frame(self.container, bg=BG_DARK)
        home.pack(fill="both", expand=True, padx=26, pady=20)
        self.active_page = home

        # ส่วนหัว
        header = tk.Frame(home, bg=BG_DARK)
        header.pack(fill="x", pady=(0, 14))

        tk.Label(
            header,
            text="🎮 SANUK HUB // มินิเกมภาษาไทยเล่นง่าย",
            font=(FONT_NAME, 19, "bold"),
            fg="#22d3ee",
            bg=BG_DARK,
        ).pack(side="left")

        tk.Button(
            header,
            text="❓ วิธีเล่น",
            command=self._show_help,
            bg="#0284c7",
            fg=TEXT_LIGHT,
            relief="flat",
            font=(FONT_NAME, 10, "bold"),
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="right")

        # การ์ดเลือกเกมทั้ง 3 เกม
        cards_row = tk.Frame(home, bg=BG_DARK)
        cards_row.pack(fill="both", expand=True, pady=8)
        for i in range(3):
            cards_row.columnconfigure(i, weight=1, uniform="card")
        cards_row.rowconfigure(0, weight=1)

        scores = load_scores()
        games = [
            {
                "key": "rps",
                "icon": "✊",
                "title": "เป่ายิงฉุบ",
                "desc": "เลือก ค้อน กรรไกร กระดาษ\nดวลกับบอทแบบรู้ผลทันที\nเล่นสนุกไม่ซับซ้อน",
                "unit": "ชนะ",
                "color": "#22d3ee",
                "btn_bg": "#0891b2",
            },
            {
                "key": "guess",
                "icon": "🔢",
                "title": "ทายตัวเลข 1-20",
                "desc": "บอทสุ่มตัวเลข 1 ถึง 20\nกดปุ่มทายพร้อมคำใบ้\nมากไป / น้อยไป",
                "unit": "รอบ",
                "color": "#10b981",
                "btn_bg": "#059669",
            },
            {
                "key": "quiz",
                "icon": "❓",
                "title": "ควิซความรู้รอบตัว",
                "desc": "ตอบคำถาม 4 ตัวเลือก\nไม่มีจับเวลา อ่านสบายๆ\nเพิ่มโจทย์เองได้ใน .txt",
                "unit": "ข้อ",
                "color": "#a855f7",
                "btn_bg": "#7c3aed",
            },
        ]

        for col, g in enumerate(games):
            card = tk.Frame(
                cards_row,
                bg=CARD_BG,
                padx=16,
                pady=18,
                highlightthickness=2,
                highlightbackground=g["color"],
            )
            card.grid(row=0, column=col, sticky="nsew", padx=8, pady=6)

            tk.Label(card, text=g["icon"], font=(FONT_NAME, 34), bg=CARD_BG, fg=g["color"]).pack(pady=6)
            tk.Label(card, text=g["title"], font=(FONT_NAME, 15, "bold"), bg=CARD_BG, fg=TEXT_LIGHT).pack()
            tk.Label(
                card,
                text=g["desc"],
                font=(FONT_NAME, 10),
                bg=CARD_BG,
                fg=TEXT_MUTED,
                justify="center",
            ).pack(pady=14)

            best = scores.get(g["key"], 0)
            tk.Label(
                card,
                text=f"🏆 สถิติสูงสุด: {best} {g['unit']}",
                font=(FONT_NAME, 10, "bold"),
                bg=CARD_BG,
                fg="#facc15",
            ).pack(pady=(0, 12))

            tk.Button(
                card,
                text="▶ เล่นเลย",
                command=lambda key=g["key"]: self.open_game(key),
                bg=g["btn_bg"],
                fg=TEXT_LIGHT,
                relief="flat",
                font=(FONT_NAME, 11, "bold"),
                pady=9,
                cursor="hand2",
            ).pack(side="bottom", fill="x")

        tk.Label(
            home,
            text="ไฟล์คำถามแก้ไขง่าย: sanuk_hub/data/quiz_th.txt  |  บันทึกสถิติที่: sanuk_hub/data/scores.txt",
            font=(FONT_NAME, 9),
            fg=TEXT_MUTED,
            bg=BG_DARK,
        ).pack(pady=(8, 0))

    def open_game(self, game_key: str) -> None:
        """เปิดหน้าจอเกมตามปุ่มที่ผู้ใช้เลือก"""
        self._clear_page()
        if game_key == "rps":
            page = RockPaperScissorsFrame(self.container, on_back=self.show_home)
        elif game_key == "guess":
            page = GuessNumberFrame(self.container, on_back=self.show_home)
        else:
            page = SimpleQuizFrame(self.container, on_back=self.show_home)
        page.pack(fill="both", expand=True)
        self.active_page = page

    def _show_help(self) -> None:
        """แสดงกล่องข้อความวิธีเล่นแบบสั้น"""
        messagebox.showinfo(
            "วิธีเล่น Sanuk Hub",
            "1. เป่ายิงฉุบ: คลิกเลือก ค้อน / กรรไกร / กระดาษ เพื่อแข่งกับบอท\n"
            "2. ทายตัวเลข: กดตัวเลข 1-20 บอทจะบอกว่า 'มากไป' หรือ 'น้อยไป'\n"
            "3. ควิซความรู้รอบตัว: กดเลือกคำตอบที่ถูก เล่นสบายๆ ไม่มีจับเวลา\n\n"
            "สามารถเพิ่มคำถามควิซเองได้ที่ไฟล์ sanuk_hub/data/quiz_th.txt",
        )


def launch_sanuk_hub() -> None:
    """ฟังก์ชันเริ่มต้นเปิดหน้าต่างโปรแกรม"""
    root = tk.Tk()
    SanukHubApp(root)
    root.mainloop()
