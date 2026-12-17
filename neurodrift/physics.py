"""ระบบฟิสิกส์รถแข่ง 2 มิติ เซนเซอร์เลเซอร์ Raycast และตัวตรวจจับการชนแบบ Vectorized"""

from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

# มุมยิงเซนเซอร์ 5 ทิศทาง (-60, -30, 0, +30, +60 องศา)
RAY_ANGLES = np.deg2rad([-60.0, -30.0, 0.0, 30.0, 60.0])
MAX_RAY_DIST = 180.0
MAX_SPEED = 7.4
MIN_SPEED = -2.0
ACCEL = 0.28
BRAKE_DECEL = 0.36
DRAG = 0.035
TURN_RATE = 0.078
CAR_HIT_RADIUS = 5.5
CAR_FRONT_OFFSET = 6.5
MAX_IDLE_TICKS = 110
MAX_GEN_TICKS = 1800


def cast_rays_batch(
    positions: np.ndarray,
    angles: np.ndarray,
    walls: np.ndarray,
    ray_angles: np.ndarray = RAY_ANGLES,
    max_dist: float = MAX_RAY_DIST,
) -> tuple[np.ndarray, np.ndarray]:
    """ยิงเลเซอร์ R เส้นต่อรถ 1 คัน ตัดกับกำแพง M เส้นพร้อมกันทั้งฝูงในรอบเดียว

    คืนค่า:
        distances: (N, R) ระยะห่างถึงกำแพงในหน่วยพิกเซล [0, max_dist]
        hit_points: (N, R, 2) พิกัดจุดกระทบของเลเซอร์
    """
    n_cars = len(positions)
    n_rays = len(ray_angles)
    if n_cars == 0:
        return np.empty((0, n_rays), dtype=np.float64), np.empty((0, n_rays, 2), dtype=np.float64)

    total_angles = angles[:, None] + ray_angles[None, :]  # (N, R)
    dirs = np.stack([np.cos(total_angles), np.sin(total_angles)], axis=-1)  # (N, R, 2)

    if len(walls) == 0:
        distances = np.full((n_cars, n_rays), max_dist, dtype=np.float64)
        hit_points = positions[:, None, :] + dirs * max_dist
        return distances, hit_points

    w_a = walls[:, :2]  # (M, 2)
    w_b = walls[:, 2:] - w_a  # (M, 2)

    # ขยายมิติเป็น (N, R, M) เพื่อคำนวณแบบ Vectorized
    dx = dirs[:, :, None, 0]
    dy = dirs[:, :, None, 1]
    bx = w_b[None, None, :, 0]
    by = w_b[None, None, :, 1]

    denom = dx * by - dy * bx
    ao_x = w_a[None, None, :, 0] - positions[:, None, None, 0]
    ao_y = w_a[None, None, :, 1] - positions[:, None, None, 1]

    safe_denom = np.where(np.abs(denom) > 1e-8, denom, 1.0)
    t = (ao_x * by - ao_y * bx) / safe_denom
    u = (ao_x * dy - ao_y * dx) / safe_denom

    valid = (np.abs(denom) > 1e-8) & (t >= 0.0) & (t <= max_dist) & (u >= 0.0) & (u <= 1.0)
    t_masked = np.where(valid, t, max_dist)

    distances = np.min(t_masked, axis=2)  # (N, R)
    hit_points = positions[:, None, :] + dirs * distances[:, :, None]
    return distances, hit_points


def min_distance_to_walls(points: np.ndarray, walls: np.ndarray) -> np.ndarray:
    """คำนวณระยะห่างที่ใกล้ที่สุดจากแต่ละจุด (P, 2) ไปยังกำแพง (M, 4)"""
    if len(points) == 0 or len(walls) == 0:
        return np.full((len(points),), np.inf, dtype=np.float64)

    a = walls[:, :2]  # (M, 2)
    ab = walls[:, 2:] - a  # (M, 2)
    ab_len_sq = np.sum(ab * ab, axis=1)  # (M,)
    ab_len_sq_safe = np.maximum(ab_len_sq, 1e-9)

    ap = points[:, None, :] - a[None, :, :]  # (P, M, 2)
    proj = np.sum(ap * ab[None, :, :], axis=2) / ab_len_sq_safe[None, :]  # (P, M)
    proj = np.clip(proj, 0.0, 1.0)

    closest = a[None, :, :] + proj[:, :, None] * ab[None, :, :]  # (P, M, 2)
    diff = points[:, None, :] - closest
    dist_sq = np.sum(diff * diff, axis=2)
    return np.sqrt(np.min(dist_sq, axis=1))


def segments_intersect_paired(
    p1: np.ndarray,
    p2: np.ndarray,
    target_segs: np.ndarray,
) -> np.ndarray:
    """ตรวจสอบว่าเส้นทางการเคลื่อนที่ (p1 -> p2) ตัดผ่านเส้นเช็กพอยต์เป้าหมายหรือไม่"""
    r = p2 - p1  # (N, 2)
    a = target_segs[:, :2]
    s = target_segs[:, 2:] - a  # (N, 2)

    denom = r[:, 0] * s[:, 1] - r[:, 1] * s[:, 0]
    safe_denom = np.where(np.abs(denom) > 1e-8, denom, 1.0)
    qp = a - p1
    t = (qp[:, 0] * s[:, 1] - qp[:, 1] * s[:, 0]) / safe_denom
    u = (qp[:, 0] * r[:, 1] - qp[:, 1] * r[:, 0]) / safe_denom

    return (
        (np.abs(denom) > 1e-8)
        & (t >= -0.05)
        & (t <= 1.05)
        & (u >= -0.05)
        & (u <= 1.05)
    )


@dataclass
class CarFleetState:
    """สถานะของฝูงรถ N คัน (ทั้งฝูง AI หรือรถผู้เล่น)"""

    pos: np.ndarray  # ตำแหน่ง (N, 2)
    angle: np.ndarray  # มุมหน้ารถ (N,)
    speed: np.ndarray  # ความเร็ว (N,)
    steer_mem: np.ndarray  # มุมพวงมาลัยล่าสุด (N,)
    alive: np.ndarray  # สถานะยังวิ่งอยู่หรือไม่ (N,)
    next_cp: np.ndarray  # ดัชนีเช็กพอยต์ถัดไป (N,)
    checkpoints_passed: np.ndarray  # จำนวนประตูที่ผ่านแล้ว (N,)
    laps: np.ndarray  # จำนวนรอบที่วิ่งจบ (N,)
    ticks_alive: np.ndarray  # จำนวนเฟรมที่รอดชีวิต (N,)
    ticks_idle: np.ndarray  # จำนวนเฟรมที่ยังไม่ผ่านประตูถัดไป (N,)
    fitness: np.ndarray  # คะแนนความเหมาะสม Fitness (N,)
    last_rays: np.ndarray  # ระยะเลเซอร์ล่าสุด (N, 5)
    last_hit_points: np.ndarray  # จุดกระทบเลเซอร์ล่าสุด (N, 5, 2)
    trails: list[list[tuple[float, float]]] = field(default_factory=list)

    @classmethod
    def spawn(
        cls,
        count: int,
        start_pos: tuple[float, float],
        start_angle: float,
    ) -> CarFleetState:
        """ปล่อยรถจำนวน count คันที่จุดเริ่มต้นสนาม"""
        pos = np.tile(np.array(start_pos, dtype=np.float64), (count, 1))
        angle = np.full((count,), start_angle, dtype=np.float64)
        speed = np.zeros((count,), dtype=np.float64)
        steer_mem = np.zeros((count,), dtype=np.float64)
        alive = np.ones((count,), dtype=bool)
        next_cp = np.ones((count,), dtype=int)
        checkpoints_passed = np.zeros((count,), dtype=int)
        laps = np.zeros((count,), dtype=int)
        ticks_alive = np.zeros((count,), dtype=int)
        ticks_idle = np.zeros((count,), dtype=int)
        fitness = np.zeros((count,), dtype=np.float64)
        last_rays = np.full((count, len(RAY_ANGLES)), MAX_RAY_DIST, dtype=np.float64)
        last_hit_points = np.zeros((count, len(RAY_ANGLES), 2), dtype=np.float64)
        trails = [[] for _ in range(count)]
        return cls(
            pos=pos,
            angle=angle,
            speed=speed,
            steer_mem=steer_mem,
            alive=alive,
            next_cp=next_cp,
            checkpoints_passed=checkpoints_passed,
            laps=laps,
            ticks_alive=ticks_alive,
            ticks_idle=ticks_idle,
            fitness=fitness,
            last_rays=last_rays,
            last_hit_points=last_hit_points,
            trails=trails,
        )

    def build_inputs(self) -> np.ndarray:
        """สร้างเวกเตอร์อินพุต 7 ค่า (เลเซอร์ 5 ทิศ + ความเร็ว + พวงมาลัย)"""
        norm_rays = self.last_rays / MAX_RAY_DIST
        norm_speed = self.speed / MAX_SPEED
        return np.column_stack([norm_rays, norm_speed, self.steer_mem])

    def sense(self, walls: np.ndarray) -> None:
        """อัปเดตระยะเซนเซอร์เลเซอร์ให้รถทุกคันที่ยังวิ่งอยู่"""
        alive_idx = np.flatnonzero(self.alive)
        if len(alive_idx) == 0:
            return
        dists, hits = cast_rays_batch(self.pos[alive_idx], self.angle[alive_idx], walls)
        self.last_rays[alive_idx] = dists
        self.last_hit_points[alive_idx] = hits

    def step(
        self,
        actions: np.ndarray,
        walls: np.ndarray,
        checkpoints: np.ndarray,
        is_player: bool = False,
        record_trails: bool = True,
    ) -> None:
        """ขยับฟิสิกส์ของรถทุกคันที่ยังรอดไปข้างหน้า 1 จังหวะ"""
        alive_idx = np.flatnonzero(self.alive)
        if len(alive_idx) == 0:
            return

        steer_cmd = np.clip(actions[alive_idx, 0], -1.0, 1.0)
        throttle_cmd = np.clip(actions[alive_idx, 1], -1.0, 1.0)

        spd = self.speed[alive_idx]
        # คำนวณคันเร่ง/เบรก และแรงต้านอากาศ
        accel = np.where(throttle_cmd >= 0.0, throttle_cmd * ACCEL, throttle_cmd * BRAKE_DECEL)
        spd = spd + accel
        spd = spd * (1.0 - DRAG)
        spd = np.clip(spd, MIN_SPEED, MAX_SPEED)

        # อัตราการเลี้ยวแปรผันตามความเร็วเพื่อให้เข้าโค้งได้สมจริง
        turn_factor = np.clip(np.abs(spd) / 2.2, 0.25, 1.15)
        turn_dir = np.where(spd >= -0.05, 1.0, -1.0)
        ang = self.angle[alive_idx] + steer_cmd * TURN_RATE * turn_factor * turn_dir

        prev_pos = self.pos[alive_idx].copy()
        vel = np.column_stack([np.cos(ang), np.sin(ang)]) * spd[:, None]
        new_pos = prev_pos + vel

        self.speed[alive_idx] = spd
        self.angle[alive_idx] = ang
        self.steer_mem[alive_idx] = steer_cmd
        self.pos[alive_idx] = new_pos
        self.ticks_alive[alive_idx] += 1
        self.ticks_idle[alive_idx] += 1

        # เก็บรอยเส้นวิ่งท้ายรถสำหรับวาดบนจอ
        if record_trails:
            for idx, p in zip(alive_idx, new_pos):
                tr = self.trails[idx]
                tr.append((float(p[0]), float(p[1])))
                if len(tr) > 26:
                    del tr[0]

        # ตรวจจับการผ่านจุดเช็กพอยต์
        n_cp = len(checkpoints)
        if n_cp > 0:
            target_idx = self.next_cp[alive_idx] % n_cp
            target_segs = checkpoints[target_idx]
            crossed = segments_intersect_paired(prev_pos, new_pos, target_segs)
            if np.any(crossed):
                c_cars = alive_idx[crossed]
                self.checkpoints_passed[c_cars] += 1
                self.next_cp[c_cars] = (self.next_cp[c_cars] + 1) % n_cp
                self.ticks_idle[c_cars] = 0
                # นับรอบเมื่อวนกลับมาผ่านเส้นชัย (index 0 -> 1)
                lap_done = (self.next_cp[c_cars] == 1) & (self.checkpoints_passed[c_cars] >= n_cp)
                self.laps[c_cars[lap_done]] += 1
                # ให้คะแนนโบนัสเมื่อผ่านประตูและวิ่งด้วยความเร็วสูง
                self.fitness[c_cars] += 100.0 + self.speed[c_cars] * 4.5

        # ให้คะแนนเล็กน้อยตามความเร็วเดินหน้าเพื่อจูงใจให้รถเร่งเครื่อง
        self.fitness[alive_idx] += np.maximum(spd, 0.0) * 0.22

        # ตรวจจับการชนกำแพงด้วยจุดศูนย์กลางและหน้ารถ (ทรงแคปซูล)
        front_pos = new_pos + np.column_stack([np.cos(ang), np.sin(ang)]) * CAR_FRONT_OFFSET
        dist_center = min_distance_to_walls(new_pos, walls)
        dist_front = min_distance_to_walls(front_pos, walls)
        crashed = (dist_center <= CAR_HIT_RADIUS) | (dist_front <= CAR_HIT_RADIUS * 0.85)

        if np.any(crashed):
            crashed_idx = alive_idx[crashed]
            self.alive[crashed_idx] = False
            if is_player:
                self.speed[crashed_idx] = 0.0

        if not is_player:
            # ตัดรอบรถ AI ที่จอดนิ่งหรือวนอยู่กับที่นานเกินไป
            still_alive = np.flatnonzero(self.alive)
            if len(still_alive) > 0:
                timed_out = (self.ticks_idle[still_alive] > MAX_IDLE_TICKS) | (
                    self.ticks_alive[still_alive] > MAX_GEN_TICKS
                )
                if np.any(timed_out):
                    self.alive[still_alive[timed_out]] = False
