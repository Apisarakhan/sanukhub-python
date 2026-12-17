"""ตัวจัดการประชากรและวิวัฒนาการ Genetic Algorithm สำหรับ NeuroDrift"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from neurodrift.neural import DEFAULT_TOPOLOGY, NeuralNet, forward_batch
from neurodrift.physics import CarFleetState
from neurodrift.tracks import Track


@dataclass
class GenerationStats:
    """สถิติสรุปผลงานของแต่ละรุ่น (Generation)"""

    generation: int
    best_fitness: float
    avg_fitness: float
    best_laps: int
    best_checkpoints: int


class EvolutionManager:
    """บริหารจัดการฝูงนักขับ AI ข้ามรุ่นด้วยหลักการคัดเลือกตามธรรมชาติ"""

    def __init__(
        self,
        pop_size: int = 40,
        elite_count: int = 4,
        mutation_rate: float = 0.16,
        mutation_sigma: float = 0.34,
        topology: tuple[int, ...] = DEFAULT_TOPOLOGY,
        seed: int | None = None,
    ) -> None:
        self.pop_size = pop_size
        self.elite_count = min(elite_count, max(1, pop_size // 4))
        self.mutation_rate = mutation_rate
        self.mutation_sigma = mutation_sigma
        self.topology = topology
        self.rng = np.random.default_rng(seed)

        self.generation = 1
        self.genomes: list[NeuralNet] = [
            NeuralNet(topology=self.topology, rng=self.rng) for _ in range(self.pop_size)
        ]
        self.history: list[GenerationStats] = []
        self.best_genome_ever: NeuralNet = self.genomes[0].clone()
        self.best_fitness_ever: float = -1.0
        self.best_laps_ever: int = 0
        self.fleet: CarFleetState | None = None

    def reset_population(self, track: Track) -> None:
        """รีเซ็ตประชากรกลับสู่รุ่นที่ 1 และสุ่มสมองใหม่ทั้งหมด"""
        self.generation = 1
        self.genomes = [
            NeuralNet(topology=self.topology, rng=self.rng) for _ in range(self.pop_size)
        ]
        self.history.clear()
        self.best_genome_ever = self.genomes[0].clone()
        self.best_fitness_ever = -1.0
        self.best_laps_ever = 0
        self.spawn_fleet(track)

    def spawn_fleet(self, track: Track) -> CarFleetState:
        """ปล่อยรถทั้งฝูงที่จุดเริ่มต้นของสนามปัจจุบัน"""
        self.fleet = CarFleetState.spawn(
            count=self.pop_size,
            start_pos=track.start_pos,
            start_angle=track.start_angle,
        )
        self.fleet.sense(track.all_walls)
        return self.fleet

    def step_tick(self, track: Track, record_trails: bool = True) -> bool:
        """จำลองการขับขี่ไปข้างหน้า 1 เฟรม คืนค่า True หากยังมีรถวิ่งอยู่"""
        if self.fleet is None:
            self.spawn_fleet(track)
        assert self.fleet is not None

        if not np.any(self.fleet.alive):
            return False

        walls = track.all_walls
        inputs = self.fleet.build_inputs()
        actions = forward_batch(self.genomes, inputs)
        self.fleet.step(
            actions=actions,
            walls=walls,
            checkpoints=track.checkpoints,
            is_player=False,
            record_trails=record_trails,
        )
        if np.any(self.fleet.alive):
            self.fleet.sense(walls)
            return True
        return False

    def get_leader_index(self) -> int:
        """หาดัชนีรถที่คะแนนสูงสุดในบรรดาคันที่ยังรอดชีวิตอยู่"""
        if self.fleet is None:
            return 0
        alive_idx = np.flatnonzero(self.fleet.alive)
        if len(alive_idx) > 0:
            best_alive = alive_idx[int(np.argmax(self.fleet.fitness[alive_idx]))]
            return int(best_alive)
        return int(np.argmax(self.fleet.fitness))

    def _tournament_select(self, order: np.ndarray, k: int = 3) -> NeuralNet:
        """คัดเลือกพ่อแม่แบบประลอง (Tournament Selection)"""
        candidates = self.rng.integers(0, len(order), size=k)
        winner = int(np.min(candidates))  # ดัชนีอันดับยิ่งน้อย คะแนนยิ่งสูง
        return self.genomes[int(order[winner])]

    def evolve_generation(self, track: Track) -> GenerationStats:
        """จัดอันดับ บันทึกสถิติ ผสมพันธุ์รุ่นถัดไป และปล่อยรถฝูงใหม่"""
        if self.fleet is None:
            self.spawn_fleet(track)
        assert self.fleet is not None

        fitness = self.fleet.fitness
        order = np.argsort(-fitness)
        best_idx = int(order[0])
        best_fit = float(fitness[best_idx])
        avg_fit = float(np.mean(fitness))
        best_laps = int(np.max(self.fleet.laps))
        best_cp = int(np.max(self.fleet.checkpoints_passed))

        if best_fit >= self.best_fitness_ever:
            self.best_fitness_ever = best_fit
            self.best_genome_ever = self.genomes[best_idx].clone()
        self.best_laps_ever = max(self.best_laps_ever, best_laps)

        stats = GenerationStats(
            generation=self.generation,
            best_fitness=best_fit,
            avg_fitness=avg_fit,
            best_laps=best_laps,
            best_checkpoints=best_cp,
        )
        self.history.append(stats)

        next_genomes: list[NeuralNet] = []
        # เก็บหัวกะทิ (Elites) ไว้โดยไม่กลายพันธุ์
        for idx in order[: self.elite_count]:
            next_genomes.append(self.genomes[int(idx)].clone())

        # รักษาสำเนาของแชมป์ตลอดกาลไว้กันคะแนนถดถอย
        if len(next_genomes) < self.pop_size:
            next_genomes.append(self.best_genome_ever.clone())

        # เติมรถสำรวจหน้าใหม่ 2 คัน เพื่อเพิ่มความหลากหลายทางพันธุกรรม
        explorers = min(2, max(0, self.pop_size - len(next_genomes)))
        for _ in range(explorers):
            next_genomes.append(NeuralNet(topology=self.topology, rng=self.rng))

        # ผสมพันธุ์และกลายพันธุ์สำหรับสมาชิกที่เหลือ
        while len(next_genomes) < self.pop_size:
            p1 = self._tournament_select(order)
            if self.rng.random() < 0.78:
                p2 = self._tournament_select(order)
                child = NeuralNet.crossover(p1, p2, self.rng)
            else:
                child = p1.clone()
            child.mutate(rate=self.mutation_rate, sigma=self.mutation_sigma, rng=self.rng)
            next_genomes.append(child)

        self.genomes = next_genomes
        self.generation += 1
        self.spawn_fleet(track)
        return stats

    def run_headless_generation(self, track: Track) -> GenerationStats:
        """จำลองทั้งรุ่นแบบไม่วาดภาพ (ความเร็วสูง) แล้วพัฒนาไปรุ่นถัดไป"""
        while self.step_tick(track, record_trails=False):
            pass
        return self.evolve_generation(track)

    def inject_champion(self, net: NeuralNet, track: Track, seed_population: bool = True) -> None:
        """นำสมองที่โหลดเข้ามาใส่เป็นแชมป์ และแตกหน่อกลายพันธุ์ให้ฝูงที่เหลือ"""
        self.best_genome_ever = net.clone()
        self.genomes[0] = net.clone()
        if seed_population:
            for i in range(1, self.pop_size):
                clone = net.clone()
                if i > 2:
                    clone.mutate(rate=self.mutation_rate, sigma=self.mutation_sigma * 0.75, rng=self.rng)
                self.genomes[i] = clone
        self.spawn_fleet(track)
