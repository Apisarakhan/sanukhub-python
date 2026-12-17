"""ระบบสร้างสนามแข่ง เส้นโค้ง Catmull-Rom และตัวสร้างสนามแบบสุ่ม"""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np


WORLD_WIDTH = 960
WORLD_HEIGHT = 640


@dataclass
class Track:
    """ข้อมูลสนามแข่งแบบวงปิด พร้อมกำแพงนอก/ใน จุดเช็กพอยต์ และสิ่งกีดขวางเสริม"""

    name: str
    walls: np.ndarray  # ขนาด (M, 4): [x1, y1, x2, y2]
    checkpoints: np.ndarray  # ขนาด (K, 4): [x1, y1, x2, y2]
    start_pos: tuple[float, float]
    start_angle: float
    outer_poly: np.ndarray  # พิกัดขอบนอกสำหรับวาดสนาม
    inner_poly: np.ndarray  # พิกัดขอบในสำหรับวาดสนาม
    centerline: np.ndarray  # แนวกึ่งกลางถนน
    custom_walls: np.ndarray | None = None

    @property
    def all_walls(self) -> np.ndarray:
        """รวมกำแพงหลักของสนามกับกำแพงที่ผู้ใช้วาดเพิ่ม"""
        if self.custom_walls is not None and len(self.custom_walls) > 0:
            return np.vstack([self.walls, self.custom_walls])
        return self.walls

    def add_custom_wall(self, x1: float, y1: float, x2: float, y2: float) -> None:
        """เพิ่มเส้นกำแพงสิ่งกีดขวางที่ผู้ใช้วาดบนสนาม"""
        seg = np.array([[x1, y1, x2, y2]], dtype=np.float64)
        if self.custom_walls is None or len(self.custom_walls) == 0:
            self.custom_walls = seg
        else:
            self.custom_walls = np.vstack([self.custom_walls, seg])

    def clear_custom_walls(self) -> None:
        """ล้างกำแพงสิ่งกีดขวางที่วาดเพิ่มทั้งหมด"""
        self.custom_walls = None


def _catmull_rom_closed(points: np.ndarray, samples_per_seg: int = 6) -> np.ndarray:
    """สร้างเส้นโค้ง Catmull-Rom แบบวนรอบจากจุดควบคุม"""
    n = len(points)
    out = []
    for i in range(n):
        p0 = points[(i - 1) % n]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pt)
    return np.asarray(out, dtype=np.float64)


def _segments_intersect(a1: np.ndarray, a2: np.ndarray, b1: np.ndarray, b2: np.ndarray) -> bool:
    """ตรวจสอบว่าส่วนของเส้นตรงสองเส้นตัดกันหรือไม่"""
    def cross(u: np.ndarray, v: np.ndarray) -> float:
        return float(u[0] * v[1] - u[1] * v[0])

    r = a2 - a1
    s = b2 - b1
    denom = cross(r, s)
    if abs(denom) < 1e-9:
        return False
    qp = b1 - a1
    t = cross(qp, s) / denom
    u = cross(qp, r) / denom
    return 0.001 < t < 0.999 and 0.001 < u < 0.999


def _poly_has_self_intersection(poly: np.ndarray) -> bool:
    """ตรวจสอบว่ารูปหลายเหลี่ยมมีเส้นขอบตัดกันเองหรือไม่"""
    n = len(poly)
    for i in range(n):
        a1, a2 = poly[i], poly[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            b1, b2 = poly[j], poly[(j + 1) % n]
            if _segments_intersect(a1, a2, b1, b2):
                return True
    return False


def build_closed_ribbon_track(
    name: str,
    control_points: list[tuple[float, float]] | np.ndarray,
    half_width: float = 54.0,
    samples_per_seg: int = 6,
    checkpoint_stride: int = 3,
) -> Track:
    """สร้างสนามแบบวงปิดพร้อมขอบถนนนอก/ในและเส้นเช็กพอยต์ตั้งฉากกับถนน"""
    ctrl = np.asarray(control_points, dtype=np.float64)
    center = _catmull_rom_closed(ctrl, samples_per_seg=samples_per_seg)
    n = len(center)

    # คำนวณเวกเตอร์สัมผัส (Tangent) และเวกเตอร์ตั้งฉาก (Normal)
    tangents = np.roll(center, -1, axis=0) - np.roll(center, 1, axis=0)
    norms = np.linalg.norm(tangents, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-6)
    tangents = tangents / norms
    normals = np.column_stack([-tangents[:, 1], tangents[:, 0]])

    # แยกขอบนอกและขอบในจากระยะเฉลี่ยเทียบกับจุดศูนย์กลางสนาม
    centroid = center.mean(axis=0)
    cand_a = center + normals * half_width
    cand_b = center - normals * half_width
    if np.mean(np.linalg.norm(cand_a - centroid, axis=1)) >= np.mean(
        np.linalg.norm(cand_b - centroid, axis=1)
    ):
        outer_poly, inner_poly = cand_a, cand_b
    else:
        outer_poly, inner_poly = cand_b, cand_a

    # แปลงรูปหลายเหลี่ยมเป็นรายการเส้นกำแพง
    outer_segs = np.hstack([outer_poly, np.roll(outer_poly, -1, axis=0)])
    inner_segs = np.hstack([inner_poly, np.roll(inner_poly, -1, axis=0)])
    walls = np.vstack([outer_segs, inner_segs])

    # วางจุดเช็กพอยต์เป็นระยะรอบสนาม
    cp_indices = np.arange(0, n, checkpoint_stride)
    checkpoints = np.hstack([inner_poly[cp_indices], outer_poly[cp_indices]])

    start_pos = (float(center[0, 0]), float(center[0, 1]))
    start_angle = float(math.atan2(tangents[0, 1], tangents[0, 0]))

    return Track(
        name=name,
        walls=walls,
        checkpoints=checkpoints,
        start_pos=start_pos,
        start_angle=start_angle,
        outer_poly=outer_poly,
        inner_poly=inner_poly,
        centerline=center,
    )


def create_neon_oval() -> Track:
    """สนามวงรีกว้างสำหรับเริ่มต้น เรียนรู้ได้ไวภายในไม่กี่รุ่น"""
    pts = [
        (240, 145),
        (480, 130),
        (730, 145),
        (835, 320),
        (730, 495),
        (480, 510),
        (240, 495),
        (125, 320),
    ]
    return build_closed_ribbon_track("วงรีนีออน", pts, half_width=58.0, samples_per_seg=6, checkpoint_stride=2)


def create_cyber_circuit() -> Track:
    """สนามโค้งตัว S สมดุล มีทั้งทางตรงความเร็วสูงและโค้งต่อเนื่อง"""
    pts = [
        (190, 160),
        (380, 120),
        (560, 185),
        (750, 125),
        (845, 235),
        (790, 390),
        (650, 490),
        (490, 395),
        (335, 505),
        (155, 455),
        (115, 300),
    ]
    return build_closed_ribbon_track("ไซเบอร์เซอร์กิต", pts, half_width=50.0, samples_per_seg=6, checkpoint_stride=3)


def create_serpent_canyon() -> Track:
    """สนามสายเทคนิค มีโค้งหักศอกและชิเคนแคบที่ท้าทาย"""
    pts = [
        (165, 135),
        (360, 110),
        (465, 225),
        (625, 115),
        (825, 160),
        (840, 315),
        (680, 355),
        (795, 495),
        (575, 535),
        (450, 415),
        (315, 530),
        (145, 465),
        (205, 320),
        (115, 225),
    ]
    return build_closed_ribbon_track("หุบเขาอสรพิษ", pts, half_width=45.0, samples_per_seg=5, checkpoint_stride=3)


def create_omega_ring() -> Track:
    """สนามวงแหวนโค้งยาวพร้อมโค้งเว้าเข้าด้านใน"""
    pts = [
        (220, 135),
        (480, 110),
        (760, 150),
        (845, 310),
        (770, 485),
        (585, 520),
        (480, 370),
        (375, 520),
        (185, 485),
        (115, 310),
    ]
    return build_closed_ribbon_track("โอเมก้าริง", pts, half_width=48.0, samples_per_seg=6, checkpoint_stride=3)


def generate_random_track(seed: int | None = None) -> Track:
    """สร้างสนามแข่งวงปิดแบบสุ่มโดยรับประกันว่าขอบถนนไม่ตัดกันเอง"""
    rng = np.random.default_rng(seed)
    cx, cy = WORLD_WIDTH * 0.5, WORLD_HEIGHT * 0.5

    for attempt in range(40):
        num_pts = int(rng.integers(10, 15))
        angles = np.linspace(0.0, 2.0 * math.pi, num_pts, endpoint=False)
        angles += rng.uniform(-0.10, 0.10, size=num_pts)
        angles.sort()

        rx = rng.uniform(220.0, 365.0, size=num_pts)
        ry = rng.uniform(140.0, 225.0, size=num_pts)
        # เกลี่ยรัศมีข้างเคียงให้โค้งสมูทขึ้น ไม่หักชันเกินไป
        rx = 0.25 * np.roll(rx, 1) + 0.5 * rx + 0.25 * np.roll(rx, -1)
        ry = 0.25 * np.roll(ry, 1) + 0.5 * ry + 0.25 * np.roll(ry, -1)

        pts = np.column_stack([cx + rx * np.cos(angles), cy + ry * np.sin(angles)])
        pts[:, 0] = np.clip(pts[:, 0], 110.0, WORLD_WIDTH - 110.0)
        pts[:, 1] = np.clip(pts[:, 1], 105.0, WORLD_HEIGHT - 105.0)

        half_w = float(rng.uniform(44.0, 52.0))
        track = build_closed_ribbon_track(
            f"สนามสุ่ม #{attempt + 1}",
            pts,
            half_width=half_w,
            samples_per_seg=5,
            checkpoint_stride=3,
        )
        if not _poly_has_self_intersection(track.inner_poly) and not _poly_has_self_intersection(
            track.outer_poly
        ):
            track.name = "สนามสุ่มอัตโนมัติ"
            return track

    return create_cyber_circuit()


PRESET_TRACKS = {
    "วงรีนีออน": create_neon_oval,
    "ไซเบอร์เซอร์กิต": create_cyber_circuit,
    "หุบเขาอสรพิษ": create_serpent_canyon,
    "โอเมก้าริง": create_omega_ring,
}

# รองรับการเรียกชื่อสนามจาก CLI ทั้งภาษาไทยและภาษาอังกฤษ
TRACK_ALIASES = {
    "Neon Oval": "วงรีนีออน",
    "Cyber Circuit": "ไซเบอร์เซอร์กิต",
    "Serpent Canyon": "หุบเขาอสรพิษ",
    "Omega Ring": "โอเมก้าริง",
}
