"""ส่วนติดต่อผู้ใช้ (GUI) สไตล์ไซเบอร์พังก์ภาษาไทย พร้อมระบบแสดงสมอง AI สดและโหมดแข่งกับ AI"""

from __future__ import annotations

import math
from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np

from neurodrift.evolution import EvolutionManager
from neurodrift.neural import NeuralNet
from neurodrift.physics import CarFleetState, MAX_RAY_DIST
from neurodrift.tracks import (
    PRESET_TRACKS,
    Track,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    generate_random_track,
)

# ชุดสีธีมไซเบอร์พังก์
BG_DARK = "#070b12"
PANEL_BG = "#0f172a"
CARD_BG = "#162033"
BORDER_COLOR = "#1e293b"
ASPHALT_COLOR = "#111827"
GRID_COLOR = "#0d1422"
WALL_CYAN = "#22d3ee"
WALL_INNER = "#06b6d4"
CUSTOM_WALL_COLOR = "#fb923c"
LEADER_COLOR = "#facc15"
PLAYER_COLOR = "#f43f5e"
AI_COLOR = "#38bdf8"
AI_DEAD_COLOR = "#334155"
TEXT_PRIMARY = "#f8fafc"
TEXT_MUTED = "#94a3b8"
ACCENT_GREEN = "#10b981"
ACCENT_PURPLE = "#a855f7"

# ฟอนต์สำหรับภาษาไทยบน Windows
THAI_FONT = "Leelawadee UI"

BRAINS_DIR = Path(__file__).resolve().parent.parent / "brains"


class NeuroDriftApp:
    """หน้าต่างหลักของห้องทดลองฝึก AI ขับรถแข่ง NeuroDrift"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("NEURODRIFT // ห้องทดลองฝึก AI ขับรถแข่ง")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(False, False)

        # สถานะการจำลอง
        self.track: Track = PRESET_TRACKS["ไซเบอร์เซอร์กิต"]()
        self.evo = EvolutionManager(pop_size=40, elite_count=4, mutation_rate=0.16)
        self.evo.spawn_fleet(self.track)

        self.running = True
        self.sim_speed = 1
        self.show_rays = tk.BooleanVar(value=True)
        self.show_checkpoints = tk.BooleanVar(value=True)
        self.draw_mode = False
        self.race_mode = False
        self.fast_train_remaining = 0

        # สถานะการลากเมาส์วาดกำแพง
        self._drag_start: tuple[float, float] | None = None
        self._drag_current: tuple[float, float] | None = None

        # สถานะรถของผู้เล่น (โหมดแข่งกับ AI)
        self.player_fleet: CarFleetState | None = None
        self.pressed_keys: set[str] = set()

        # ตัวจับเวลาเฟรมเรต
        self._last_frame_t = time.perf_counter()
        self._fps = 60.0

        self._build_ui()
        self._bind_events()
        self._schedule_loop()

    def _build_ui(self) -> None:
        """สร้างองค์ประกอบหน้าจอทั้งหมด"""
        container = tk.Frame(self.root, bg=BG_DARK)
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # ด้านซ้าย: สนามแข่งหลัก
        canvas_frame = tk.Frame(
            container,
            bg=BORDER_COLOR,
            highlightthickness=1,
            highlightbackground="#1e3a5f",
        )
        canvas_frame.pack(side="left", fill="both")

        self.canvas = tk.Canvas(
            canvas_frame,
            width=WORLD_WIDTH,
            height=WORLD_HEIGHT,
            bg=BG_DARK,
            highlightthickness=0,
        )
        self.canvas.pack()

        # ด้านขวา: แผงควบคุมและมาตรวัดข้อมูล
        sidebar = tk.Frame(container, bg=PANEL_BG, width=360, padx=12, pady=10)
        sidebar.pack(side="right", fill="y", padx=(10, 0))
        sidebar.pack_propagate(False)

        # หัวข้อโปรแกรม
        tk.Label(
            sidebar,
            text="NEURODRIFT // ศูนย์ฝึก AI",
            font=(THAI_FONT, 14, "bold"),
            fg=WALL_CYAN,
            bg=PANEL_BG,
        ).pack(anchor="w")
        tk.Label(
            sidebar,
            text="ระบบจำลองวิวัฒนาการโครงข่ายประสาทขับรถแข่ง",
            font=(THAI_FONT, 9),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
        ).pack(anchor="w", pady=(0, 8))

        # ตารางสถิติแบบ 2x3
        stats_frame = tk.Frame(sidebar, bg=PANEL_BG)
        stats_frame.pack(fill="x", pady=(0, 8))
        self.stat_labels: dict[str, tk.Label] = {}
        stat_specs = [
            ("gen", "รุ่นที่ (GEN)", WALL_CYAN),
            ("alive", "รถที่รอดชีวิต", ACCENT_GREEN),
            ("best", "คะแนนสูงสุดรุ่นนี้", LEADER_COLOR),
            ("elite", "สถิติสูงสุดตลอดกาล", ACCENT_PURPLE),
            ("laps", "รอบสูงสุด (สถิติ)", "#38bdf8"),
            ("fps", "ความเร็วจำลอง / FPS", TEXT_PRIMARY),
        ]
        for idx, (key, title, color) in enumerate(stat_specs):
            r, c = divmod(idx, 2)
            card = tk.Frame(stats_frame, bg=CARD_BG, padx=8, pady=4)
            card.grid(row=r, column=c, sticky="nsew", padx=3, pady=3)
            stats_frame.columnconfigure(c, weight=1)
            tk.Label(
                card,
                text=title,
                font=(THAI_FONT, 8, "bold"),
                fg=TEXT_MUTED,
                bg=CARD_BG,
            ).pack(anchor="w")
            lbl = tk.Label(
                card,
                text="0",
                font=(THAI_FONT, 11, "bold"),
                fg=color,
                bg=CARD_BG,
            )
            lbl.pack(anchor="w")
            self.stat_labels[key] = lbl

        # กราฟแสดงสมอง AI ผู้นำแบบเรียลไทม์
        tk.Label(
            sidebar,
            text="สมอง AI ผู้นำแบบสด (LIVE NEURAL BRAIN)",
            font=(THAI_FONT, 9, "bold"),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
        ).pack(anchor="w", pady=(4, 2))
        self.brain_canvas = tk.Canvas(
            sidebar,
            width=336,
            height=154,
            bg=BG_DARK,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
        )
        self.brain_canvas.pack(fill="x")

        # กราฟพัฒนาการคะแนนข้ามรุ่น
        tk.Label(
            sidebar,
            text="กราฟพัฒนาการคะแนน (สูงสุด vs เฉลี่ย)",
            font=(THAI_FONT, 9, "bold"),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
        ).pack(anchor="w", pady=(7, 2))
        self.chart_canvas = tk.Canvas(
            sidebar,
            width=336,
            height=94,
            bg=BG_DARK,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
        )
        self.chart_canvas.pack(fill="x")

        # แถวเลือกสนามแข่ง
        track_row = tk.Frame(sidebar, bg=PANEL_BG)
        track_row.pack(fill="x", pady=(8, 4))
        tk.Label(
            track_row,
            text="สนามแข่ง:",
            font=(THAI_FONT, 9, "bold"),
            fg=TEXT_PRIMARY,
            bg=PANEL_BG,
        ).pack(side="left")

        self.track_var = tk.StringVar(value="ไซเบอร์เซอร์กิต")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Cyber.TCombobox",
            fieldbackground=CARD_BG,
            background=CARD_BG,
            foreground=TEXT_PRIMARY,
            arrowcolor=WALL_CYAN,
        )
        self.track_combo = ttk.Combobox(
            track_row,
            textvariable=self.track_var,
            values=list(PRESET_TRACKS.keys()),
            state="readonly",
            width=16,
            font=(THAI_FONT, 9),
            style="Cyber.TCombobox",
        )
        self.track_combo.pack(side="left", padx=6, fill="x", expand=True)
        self.track_combo.bind("<<ComboboxSelected>>", self._on_select_track)

        self._make_btn(track_row, "สุ่มสนาม", self._on_random_track, bg="#1d4ed8", width=9).pack(
            side="right"
        )

        # แถวปุ่มควบคุมการเทรน
        play_row = tk.Frame(sidebar, bg=PANEL_BG)
        play_row.pack(fill="x", pady=3)
        self.play_btn = self._make_btn(play_row, "หยุดชั่วคราว", self._on_toggle_play, bg="#0f766e")
        self.play_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._make_btn(play_row, "ข้ามรุ่น", self._on_next_gen, bg="#334155").pack(
            side="left", fill="x", expand=True, padx=3
        )
        self.fast_btn = self._make_btn(
            play_row, "เทรนไว +10", self._on_fast_train, bg="#7c3aed"
        )
        self.fast_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))

        # แถวเลือกความเร็วการจำลอง
        spd_row = tk.Frame(sidebar, bg=PANEL_BG)
        spd_row.pack(fill="x", pady=3)
        tk.Label(
            spd_row,
            text="ความเร็ว:",
            font=(THAI_FONT, 9, "bold"),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
        ).pack(side="left", padx=(0, 6))
        self.speed_btns: dict[int, tk.Button] = {}
        for spd in (1, 2, 5, 10):
            b = self._make_btn(
                spd_row,
                f"{spd}x",
                lambda s=spd: self._set_speed(s),
                bg=WALL_INNER if spd == 1 else CARD_BG,
                fg="#020617" if spd == 1 else TEXT_PRIMARY,
                width=4,
            )
            b.pack(side="left", padx=2, fill="x", expand=True)
            self.speed_btns[spd] = b

        # แถวโหมดโต้ตอบ (แข่งกับ AI + วาดกำแพง)
        mode_row = tk.Frame(sidebar, bg=PANEL_BG)
        mode_row.pack(fill="x", pady=4)
        self.race_btn = self._make_btn(
            mode_row, "แข่งกับ AI (WASD)", self._on_toggle_race, bg="#be123c"
        )
        self.race_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.draw_btn = self._make_btn(
            mode_row, "วาดกำแพง", self._on_toggle_draw, bg="#b45309"
        )
        self.draw_btn.pack(side="left", fill="x", expand=True, padx=3)
        self._make_btn(mode_row, "ล้าง", self._on_clear_walls, bg="#334155", width=5).pack(
            side="left", padx=(3, 0)
        )

        # ตัวเลือกการแสดงผลและแถบปรับอัตราการกลายพันธุ์
        opts_row = tk.Frame(sidebar, bg=PANEL_BG)
        opts_row.pack(fill="x", pady=(2, 0))
        tk.Checkbutton(
            opts_row,
            text="แสดงเซนเซอร์เลเซอร์",
            variable=self.show_rays,
            bg=PANEL_BG,
            fg=TEXT_PRIMARY,
            selectcolor=CARD_BG,
            activebackground=PANEL_BG,
            activeforeground=WALL_CYAN,
            font=(THAI_FONT, 8),
        ).pack(side="left")
        tk.Checkbutton(
            opts_row,
            text="แสดงจุดเช็กพอยต์",
            variable=self.show_checkpoints,
            bg=PANEL_BG,
            fg=TEXT_PRIMARY,
            selectcolor=CARD_BG,
            activebackground=PANEL_BG,
            activeforeground=WALL_CYAN,
            font=(THAI_FONT, 8),
        ).pack(side="left", padx=(10, 0))

        mut_row = tk.Frame(sidebar, bg=PANEL_BG)
        mut_row.pack(fill="x", pady=(2, 4))
        self.mut_label = tk.Label(
            mut_row,
            text=f"กลายพันธุ์: {self.evo.mutation_rate:.2f}",
            font=(THAI_FONT, 8),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
            width=15,
            anchor="w",
        )
        self.mut_label.pack(side="left")
        self.mut_scale = tk.Scale(
            mut_row,
            from_=0.02,
            to=0.45,
            resolution=0.01,
            orient="horizontal",
            showvalue=False,
            bg=PANEL_BG,
            fg=WALL_CYAN,
            troughcolor=CARD_BG,
            highlightthickness=0,
            command=self._on_mutation_change,
        )
        self.mut_scale.set(self.evo.mutation_rate)
        self.mut_scale.pack(side="right", fill="x", expand=True)

        # แถวบันทึก / โหลด / รีเซ็ตสมอง AI
        io_row = tk.Frame(sidebar, bg=PANEL_BG)
        io_row.pack(fill="x", pady=(2, 0))
        self._make_btn(io_row, "บันทึกสมอง", self._on_save_brain, bg="#1e293b").pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        self._make_btn(io_row, "โหลดสมอง", self._on_load_brain, bg="#1e293b").pack(
            side="left", fill="x", expand=True, padx=3
        )
        self._make_btn(io_row, "รีเซ็ตฝูงรถ", self._on_reset_pop, bg="#475569").pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

    def _make_btn(
        self,
        parent: tk.Widget,
        text: str,
        command,
        bg: str = CARD_BG,
        fg: str = TEXT_PRIMARY,
        width: int | None = None,
    ) -> tk.Button:
        """ตัวช่วยสร้างปุ่มสไตล์เรียบหรู"""
        kw = dict(
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=WALL_CYAN,
            activeforeground="#020617",
            relief="flat",
            bd=0,
            font=(THAI_FONT, 8, "bold"),
            pady=5,
            cursor="hand2",
        )
        if width is not None:
            kw["width"] = width
        return tk.Button(parent, **kw)

    def _bind_events(self) -> None:
        """ผูกอีเวนต์คีย์บอร์ดและเมาส์"""
        self.root.bind("<KeyPress>", self._on_key_press)
        self.root.bind("<KeyRelease>", self._on_key_release)
        self.root.bind("<FocusOut>", lambda _e: self.pressed_keys.clear())

        self.canvas.bind("<ButtonPress-1>", self._on_canvas_down)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_up)

    # --- ตัวจัดการเหตุการณ์ (Event Handlers) ---

    def _on_key_press(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.pressed_keys.add(key)
        if key == "space" and self.race_mode:
            self._spawn_player()

    def _on_key_release(self, event: tk.Event) -> None:
        self.pressed_keys.discard(event.keysym.lower())

    def _on_canvas_down(self, event: tk.Event) -> None:
        if not self.draw_mode:
            return
        self._drag_start = (float(event.x), float(event.y))
        self._drag_current = (float(event.x), float(event.y))

    def _on_canvas_drag(self, event: tk.Event) -> None:
        if not self.draw_mode or self._drag_start is None:
            return
        self._drag_current = (float(event.x), float(event.y))

    def _on_canvas_up(self, event: tk.Event) -> None:
        if not self.draw_mode or self._drag_start is None:
            return
        x1, y1 = self._drag_start
        x2, y2 = float(event.x), float(event.y)
        self._drag_start = None
        self._drag_current = None
        if math.hypot(x2 - x1, y2 - y1) >= 8.0:
            self.track.add_custom_wall(x1, y1, x2, y2)

    def _on_select_track(self, _event=None) -> None:
        name = self.track_var.get()
        if name in PRESET_TRACKS:
            self.track = PRESET_TRACKS[name]()
            self.evo.spawn_fleet(self.track)
            if self.race_mode:
                self._spawn_player()

    def _on_random_track(self) -> None:
        self.track = generate_random_track()
        self.track_var.set("สนามสุ่มอัตโนมัติ")
        self.evo.spawn_fleet(self.track)
        if self.race_mode:
            self._spawn_player()

    def _on_toggle_play(self) -> None:
        self.running = not self.running
        self.play_btn.configure(
            text="หยุดชั่วคราว" if self.running else "เล่นต่อ",
            bg="#0f766e" if self.running else "#15803d",
        )

    def _on_next_gen(self) -> None:
        self.evo.evolve_generation(self.track)
        if self.race_mode:
            self._spawn_player()

    def _on_fast_train(self) -> None:
        self.fast_train_remaining += 10
        self.fast_btn.configure(text=f"กำลังเทรน ({self.fast_train_remaining})")

    def _set_speed(self, spd: int) -> None:
        self.sim_speed = spd
        for s, btn in self.speed_btns.items():
            if s == spd:
                btn.configure(bg=WALL_INNER, fg="#020617")
            else:
                btn.configure(bg=CARD_BG, fg=TEXT_PRIMARY)

    def _on_toggle_race(self) -> None:
        self.race_mode = not self.race_mode
        if self.race_mode:
            self.draw_mode = False
            self.draw_btn.configure(bg="#b45309", fg=TEXT_PRIMARY, text="วาดกำแพง")
            self.race_btn.configure(bg=PLAYER_COLOR, text="กำลังแข่ง! [Space=เกิดใหม่]")
            self._spawn_player()
            self.root.focus_set()
        else:
            self.player_fleet = None
            self.race_btn.configure(bg="#be123c", text="แข่งกับ AI (WASD)")

    def _on_toggle_draw(self) -> None:
        self.draw_mode = not self.draw_mode
        if self.draw_mode:
            self.draw_btn.configure(bg=CUSTOM_WALL_COLOR, fg="#020617", text="กำลังวาด (คลิกลาก)")
        else:
            self.draw_btn.configure(bg="#b45309", fg=TEXT_PRIMARY, text="วาดกำแพง")

    def _on_clear_walls(self) -> None:
        self.track.clear_custom_walls()

    def _on_mutation_change(self, val: str) -> None:
        rate = float(val)
        self.evo.mutation_rate = rate
        self.mut_label.configure(text=f"กลายพันธุ์: {rate:.2f}")

    def _on_save_brain(self) -> None:
        BRAINS_DIR.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            title="บันทึกสมอง AI แชมเปี้ยน",
            initialdir=str(BRAINS_DIR),
            defaultextension=".json",
            filetypes=[("ไฟล์สมอง AI (JSON)", "*.json")],
            initialfile=f"แชมป์_รุ่น{self.evo.generation}.json",
        )
        if not path:
            return
        leader_idx = self.evo.get_leader_index()
        assert self.evo.fleet is not None
        if self.evo.best_fitness_ever > float(self.evo.fleet.fitness[leader_idx]):
            brain = self.evo.best_genome_ever
            fit = self.evo.best_fitness_ever
        else:
            brain = self.evo.genomes[leader_idx]
            fit = float(self.evo.fleet.fitness[leader_idx])
        brain.save_json(
            path,
            metadata={
                "track": self.track.name,
                "generation": self.evo.generation,
                "fitness": round(fit, 2),
            },
        )
        messagebox.showinfo(
            "บันทึกสำเร็จ",
            f"บันทึกสมอง AI แชมเปี้ยนเรียบร้อยแล้ว:\n{Path(path).name}\nคะแนน: {fit:.1f}",
        )

    def _on_load_brain(self) -> None:
        BRAINS_DIR.mkdir(parents=True, exist_ok=True)
        path = filedialog.askopenfilename(
            title="เลือกไฟล์สมอง AI เพื่อโหลด",
            initialdir=str(BRAINS_DIR),
            filetypes=[("ไฟล์สมอง AI (JSON)", "*.json")],
        )
        if not path:
            return
        try:
            net, meta = NeuralNet.load_json(path)
            self.evo.inject_champion(net, self.track, seed_population=True)
            if self.race_mode:
                self._spawn_player()
            info = (
                f"โหลดสมอง AI สำเร็จ!\n"
                f"สนามที่ฝึก: {meta.get('track', 'ไม่ระบุ')}\n"
                f"คะแนนสูงสุด: {meta.get('fitness', 'ไม่ระบุ')}"
            )
            messagebox.showinfo("โหลดสมองสำเร็จ", info)
        except Exception as exc:
            messagebox.showerror("โหลดสมองไม่สำเร็จ", f"เกิดข้อผิดพลาด:\n{exc}")

    def _on_reset_pop(self) -> None:
        self.evo.reset_population(self.track)
        if self.race_mode:
            self._spawn_player()

    def _spawn_player(self) -> None:
        """ปล่อยรถผู้เล่นที่จุดเริ่มต้นสนาม"""
        self.player_fleet = CarFleetState.spawn(
            1, self.track.start_pos, self.track.start_angle
        )
        self.player_fleet.sense(self.track.all_walls)

    # --- ลูปหลักของโปรแกรม ---

    def _schedule_loop(self) -> None:
        self._tick()
        self.root.after(16, self._schedule_loop)

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = max(now - self._last_frame_t, 1e-4)
        self._last_frame_t = now
        self._fps = 0.85 * self._fps + 0.15 * (1.0 / dt)

        if self.fast_train_remaining > 0:
            self.evo.run_headless_generation(self.track)
            self.fast_train_remaining -= 1
            if self.fast_train_remaining == 0:
                self.fast_btn.configure(text="เทรนไว +10")
                if self.race_mode:
                    self._spawn_player()
            else:
                self.fast_btn.configure(text=f"กำลังเทรน ({self.fast_train_remaining})")
        elif self.running:
            steps = 1 if self.race_mode else self.sim_speed
            for _ in range(steps):
                still_alive = self.evo.step_tick(self.track, record_trails=True)
                if not still_alive:
                    self.evo.evolve_generation(self.track)
                    if self.race_mode:
                        self._spawn_player()
                    break
                if self.race_mode and self.player_fleet is not None:
                    self._step_player()

        self._render_world()
        self._render_telemetry_and_brain()
        self._render_chart()

    def _step_player(self) -> None:
        """อ่านปุ่มกดจากผู้เล่นเพื่อบังคับรถในโหมดแข่งกับ AI"""
        if self.player_fleet is None or not bool(self.player_fleet.alive[0]):
            return
        steer = 0.0
        if "a" in self.pressed_keys or "left" in self.pressed_keys:
            steer -= 1.0
        if "d" in self.pressed_keys or "right" in self.pressed_keys:
            steer += 1.0

        throttle = 0.0
        if "w" in self.pressed_keys or "up" in self.pressed_keys:
            throttle += 1.0
        if "s" in self.pressed_keys or "down" in self.pressed_keys:
            throttle -= 1.0

        actions = np.array([[steer, throttle]], dtype=np.float64)
        self.player_fleet.step(
            actions=actions,
            walls=self.track.all_walls,
            checkpoints=self.track.checkpoints,
            is_player=True,
            record_trails=True,
        )
        if bool(self.player_fleet.alive[0]):
            self.player_fleet.sense(self.track.all_walls)

    # --- การวาดภาพบนแคนวาส ---

    def _render_world(self) -> None:
        """วาดสนาม รถแข่ง เซนเซอร์เลเซอร์ และแถบสถานะบนจอหลัก"""
        c = self.canvas
        c.delete("all")

        # 1. เส้นกริดพื้นหลังไซเบอร์
        for x in range(0, WORLD_WIDTH, 48):
            c.create_line(x, 0, x, WORLD_HEIGHT, fill=GRID_COLOR)
        for y in range(0, WORLD_HEIGHT, 48):
            c.create_line(0, y, WORLD_WIDTH, y, fill=GRID_COLOR)

        # 2. พื้นผิวถนนยางมะตอย (เจาะเกาะกลางออก)
        outer_flat = self.track.outer_poly.flatten().tolist()
        inner_flat = self.track.inner_poly.flatten().tolist()
        c.create_polygon(*outer_flat, fill=ASPHALT_COLOR, outline="")
        c.create_polygon(*inner_flat, fill=BG_DARK, outline="")

        # 3. เส้นประกลางถนน
        center_flat = self.track.centerline.flatten().tolist()
        c.create_line(*center_flat, *center_flat[:2], fill="#1e293b", dash=(6, 8), width=1)

        # 4. เส้นเช็กพอยต์และเส้นชัย
        leader_idx = self.evo.get_leader_index()
        fleet = self.evo.fleet
        leader_next_cp = int(fleet.next_cp[leader_idx]) if fleet is not None else 1

        for cp_i, seg in enumerate(self.track.checkpoints):
            x1, y1, x2, y2 = seg
            if cp_i == 0:
                c.create_line(x1, y1, x2, y2, fill="#f8fafc", width=3, dash=(5, 4))
            elif self.show_checkpoints.get():
                if cp_i == leader_next_cp % len(self.track.checkpoints):
                    c.create_line(x1, y1, x2, y2, fill=ACCENT_GREEN, width=2, dash=(4, 4))
                else:
                    c.create_line(x1, y1, x2, y2, fill="#1e293b", width=1, dash=(3, 5))

        # 5. ขอบกำแพงสนาม (เรืองแสงสีฟ้าไซอัน)
        c.create_line(*outer_flat, *outer_flat[:2], fill=WALL_CYAN, width=2.5)
        c.create_line(*inner_flat, *inner_flat[:2], fill=WALL_INNER, width=2.5)

        # กำแพงสิ่งกีดขวางที่ผู้ใช้วาดเพิ่ม
        if self.track.custom_walls is not None:
            for x1, y1, x2, y2 in self.track.custom_walls:
                c.create_line(x1, y1, x2, y2, fill=CUSTOM_WALL_COLOR, width=3, capstyle="round")

        if self._drag_start is not None and self._drag_current is not None:
            c.create_line(
                *self._drag_start,
                *self._drag_current,
                fill=CUSTOM_WALL_COLOR,
                width=2,
                dash=(4, 3),
            )

        if fleet is None:
            return

        # 6. รอยเส้นวิ่งของรถผู้นำ
        leader_trail = fleet.trails[leader_idx]
        if len(leader_trail) >= 2:
            flat_t = [coord for pt in leader_trail for coord in pt]
            c.create_line(*flat_t, fill="#713f12", width=2, smooth=True)

        # 7. รถ AI ที่ชนกำแพงแล้ว
        for i in range(self.evo.pop_size):
            if not fleet.alive[i] and i != leader_idx:
                self._draw_car(
                    float(fleet.pos[i, 0]),
                    float(fleet.pos[i, 1]),
                    float(fleet.angle[i]),
                    fill="",
                    outline=AI_DEAD_COLOR,
                    scale=0.85,
                )

        # 8. รถ AI ที่ยังวิ่งอยู่
        for i in range(self.evo.pop_size):
            if fleet.alive[i] and i != leader_idx:
                self._draw_car(
                    float(fleet.pos[i, 0]),
                    float(fleet.pos[i, 1]),
                    float(fleet.angle[i]),
                    fill="#0284c7",
                    outline=AI_COLOR,
                    scale=0.95,
                )

        # 9. ลำแสงเซนเซอร์เลเซอร์และตัวรถของผู้นำฝูง
        lx, ly = float(fleet.pos[leader_idx, 0]), float(fleet.pos[leader_idx, 1])
        lang = float(fleet.angle[leader_idx])
        if self.show_rays.get() and bool(fleet.alive[leader_idx]):
            for r_dist, hit_pt in zip(
                fleet.last_rays[leader_idx], fleet.last_hit_points[leader_idx]
            ):
                hx, hy = float(hit_pt[0]), float(hit_pt[1])
                if r_dist < 40.0:
                    ray_col = "#ef4444"
                elif r_dist < 95.0:
                    ray_col = LEADER_COLOR
                else:
                    ray_col = ACCENT_GREEN
                c.create_line(lx, ly, hx, hy, fill=ray_col, width=1.4)
                if r_dist < MAX_RAY_DIST - 1.0:
                    c.create_oval(hx - 2.5, hy - 2.5, hx + 2.5, hy + 2.5, fill=ray_col, outline="")

        self._draw_car(
            lx,
            ly,
            lang,
            fill=LEADER_COLOR if fleet.alive[leader_idx] else "#78350f",
            outline="#fef08a",
            scale=1.15,
        )

        # 10. รถผู้เล่น (โหมดแข่งกับ AI)
        if self.race_mode and self.player_fleet is not None:
            ptrail = self.player_fleet.trails[0]
            if len(ptrail) >= 2:
                flat_pt = [coord for pt in ptrail for coord in pt]
                c.create_line(*flat_pt, fill="#881337", width=2.5, smooth=True)
            px, py = float(self.player_fleet.pos[0, 0]), float(self.player_fleet.pos[0, 1])
            pang = float(self.player_fleet.angle[0])
            palive = bool(self.player_fleet.alive[0])
            self._draw_car(
                px,
                py,
                pang,
                fill=PLAYER_COLOR if palive else "#4c0519",
                outline="#fda4af",
                scale=1.2,
            )

        # 11. แถบแจ้งสถานะมุมซ้ายบนของสนาม
        if self.fast_train_remaining > 0:
            mode_txt = f"กำลังเทรนความเร็วสูง (เหลืออีก {self.fast_train_remaining} รุ่น)"
            mode_col = ACCENT_PURPLE
        elif self.draw_mode:
            mode_txt = "โหมดวาดกำแพง: คลิกค้างแล้วลากบนสนามเพื่อวางสิ่งกีดขวาง"
            mode_col = CUSTOM_WALL_COLOR
        elif self.race_mode:
            if self.player_fleet is not None and bool(self.player_fleet.alive[0]):
                plaps = int(self.player_fleet.laps[0])
                pcp = int(self.player_fleet.checkpoints_passed[0])
                pspd = float(self.player_fleet.speed[0]) * 25.0
                mode_txt = (
                    f"โหมดแข่งกับ AI | บังคับ WASD/ลูกศร | รอบ: {plaps} | ผ่านจุด: {pcp} | {pspd:.0f} กม./ชม."
                )
                mode_col = PLAYER_COLOR
            else:
                mode_txt = "รถชนกำแพงแล้ว! กดปุ่ม SPACE เพื่อเกิดใหม่ที่จุดสตาร์ท"
                mode_col = "#ef4444"
        elif not self.running:
            mode_txt = "หยุดการจำลองชั่วคราว (PAUSED)"
            mode_col = LEADER_COLOR
        else:
            mode_txt = f"กำลังฝึกสอน AI // สนาม: {self.track.name}"
            mode_col = WALL_CYAN

        box_w = max(240, 26 + len(mode_txt) * 7)
        c.create_rectangle(10, 10, box_w, 36, fill="#090d16", outline=BORDER_COLOR)
        c.create_text(18, 23, text=mode_txt, anchor="w", fill=mode_col, font=(THAI_FONT, 9, "bold"))

    def _draw_car(
        self,
        x: float,
        y: float,
        angle: float,
        fill: str,
        outline: str,
        scale: float = 1.0,
    ) -> None:
        """วาดตัวรถทรงหัวลูกศรตามตำแหน่งและองศา"""
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        local_pts = [
            (10.5 * scale, 0.0),
            (-7.0 * scale, 5.6 * scale),
            (-4.2 * scale, 0.0),
            (-7.0 * scale, -5.6 * scale),
        ]
        world_pts = []
        for lx, ly in local_pts:
            wx = x + lx * cos_a - ly * sin_a
            wy = y + lx * sin_a + ly * cos_a
            world_pts.extend((wx, wy))
        self.canvas.create_polygon(*world_pts, fill=fill, outline=outline, width=1.4)

    def _render_telemetry_and_brain(self) -> None:
        """อัปเดตตัวเลขสถิติและวาดภาพการทำงานของโครงข่ายประสาท AI ผู้นำ"""
        fleet = self.evo.fleet
        if fleet is None:
            return
        alive_cnt = int(np.sum(fleet.alive))
        leader_idx = self.evo.get_leader_index()
        gen_best = float(np.max(fleet.fitness))
        max_laps = int(np.max(fleet.laps))

        self.stat_labels["gen"].configure(text=f"รุ่น {self.evo.generation}")
        self.stat_labels["alive"].configure(text=f"{alive_cnt} / {self.evo.pop_size} คัน")
        self.stat_labels["best"].configure(text=f"{gen_best:.0f}")
        self.stat_labels["elite"].configure(text=f"{max(0.0, self.evo.best_fitness_ever):.0f}")
        self.stat_labels["laps"].configure(text=f"{max_laps} รอบ (สถิติ: {self.evo.best_laps_ever})")
        self.stat_labels["fps"].configure(text=f"{self.sim_speed}x / {self._fps:.0f} FPS")

        # วาดโครงข่ายประสาท AI ผู้นำ
        bc = self.brain_canvas
        bc.delete("all")

        inputs = fleet.build_inputs()[leader_idx]
        leader_net = self.evo.genomes[leader_idx]
        _, activations = leader_net.forward_with_activations(inputs)

        w_canvas, h_canvas = 336, 154
        layers = leader_net.topology
        n_layers = len(layers)
        x_positions = [46 + i * ((w_canvas - 112) / max(1, n_layers - 1)) for i in range(n_layers)]

        node_coords: list[list[tuple[float, float]]] = []
        for l_idx, count in enumerate(layers):
            y_pad = 16
            avail_h = h_canvas - 2 * y_pad
            if count == 1:
                ys = [h_canvas / 2]
            else:
                ys = [y_pad + j * (avail_h / (count - 1)) for j in range(count)]
            node_coords.append([(x_positions[l_idx], y) for y in ys])

        # วาดเส้นเชื่อมน้ำหนักที่สำคัญ
        for l_idx, w_mat in enumerate(leader_net.weights):
            src_pts = node_coords[l_idx]
            dst_pts = node_coords[l_idx + 1]
            for i, (x1, y1) in enumerate(src_pts):
                for j, (x2, y2) in enumerate(dst_pts):
                    weight = float(w_mat[i, j])
                    if abs(weight) < 0.22:
                        continue
                    col = "#0891b2" if weight > 0 else "#9f1239"
                    width = 1.0 if abs(weight) < 0.9 else 1.8
                    bc.create_line(x1, y1, x2, y2, fill=col, width=width)

        # วาดโหนดประสาทตามระดับสัญญาณไฟฟ้ารายเฟรม
        in_labels = ["ซ้าย60", "ซ้าย30", "หน้า", "ขวา30", "ขวา60", "เร็ว", "เลี้ยว"]
        out_labels = ["พวงมาลัย", "คันเร่ง"]
        for l_idx, pts in enumerate(node_coords):
            acts = activations[l_idx]
            for j, (nx, ny) in enumerate(pts):
                val = float(acts[j])
                intensity = min(1.0, abs(val))
                if val >= 0:
                    r = int(15 + 20 * intensity)
                    g = int(30 + 190 * intensity)
                    b = int(50 + 205 * intensity)
                else:
                    r = int(40 + 210 * intensity)
                    g = int(20 + 40 * intensity)
                    b = int(45 + 75 * intensity)
                fill_hex = f"#{r:02x}{g:02x}{b:02x}"
                rad = 5.0 if l_idx in (1, 2) else 5.5
                bc.create_oval(
                    nx - rad,
                    ny - rad,
                    nx + rad,
                    ny + rad,
                    fill=fill_hex,
                    outline="#cbd5e1" if intensity > 0.5 else "#475569",
                )
                if l_idx == 0:
                    bc.create_text(
                        nx - 8,
                        ny,
                        text=in_labels[j],
                        anchor="e",
                        fill=TEXT_MUTED,
                        font=(THAI_FONT, 7),
                    )
                elif l_idx == n_layers - 1:
                    bc.create_text(
                        nx + 8,
                        ny,
                        text=f"{out_labels[j]} {val:+.2f}",
                        anchor="w",
                        fill=TEXT_PRIMARY,
                        font=(THAI_FONT, 7, "bold"),
                    )

    def _render_chart(self) -> None:
        """วาดกราฟเส้นแสดงพัฒนาการคะแนนของ AI ข้ามรุ่น"""
        cc = self.chart_canvas
        cc.delete("all")
        w, h = 336, 94
        history = self.evo.history
        if len(history) < 2:
            cc.create_text(
                w / 2,
                h / 2,
                text="รอจบรุ่นที่ 1 และ 2 เพื่อแสดงกราฟพัฒนาการ...",
                fill=TEXT_MUTED,
                font=(THAI_FONT, 8),
            )
            return

        recent = history[-50:]
        max_fit = max(max(s.best_fitness for s in recent), 10.0)
        n = len(recent)
        pad_x, pad_y = 10, 14
        plot_w = w - 2 * pad_x
        plot_h = h - 2 * pad_y

        best_pts = []
        avg_pts = []
        for idx, st in enumerate(recent):
            x = pad_x + (idx / max(1, n - 1)) * plot_w
            yb = h - pad_y - (st.best_fitness / max_fit) * plot_h
            ya = h - pad_y - (st.avg_fitness / max_fit) * plot_h
            best_pts.extend((x, yb))
            avg_pts.extend((x, ya))

        cc.create_line(*avg_pts, fill=ACCENT_PURPLE, width=1.6, smooth=True)
        cc.create_line(*best_pts, fill=WALL_CYAN, width=2.0, smooth=True)
        cc.create_text(
            12,
            10,
            text=f"สูงสุด: {max_fit:.0f}",
            anchor="w",
            fill=WALL_CYAN,
            font=(THAI_FONT, 8, "bold"),
        )
        cc.create_text(
            w - 10,
            10,
            text=f"เฉลี่ยล่าสุด: {recent[-1].avg_fitness:.0f}",
            anchor="e",
            fill=ACCENT_PURPLE,
            font=(THAI_FONT, 8),
        )


def launch_app() -> None:
    """เปิดหน้าต่างโปรแกรม NeuroDrift"""
    root = tk.Tk()
    NeuroDriftApp(root)
    root.mainloop()
