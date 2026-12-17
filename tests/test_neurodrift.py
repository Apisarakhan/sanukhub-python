"""ชุดทดสอบ Unit Tests และ Integration Tests สำหรับโปรเจค NeuroDrift"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

import numpy as np

from neurodrift.evolution import EvolutionManager
from neurodrift.neural import NeuralNet, forward_batch
from neurodrift.physics import CarFleetState, cast_rays_batch, min_distance_to_walls
from neurodrift.tracks import PRESET_TRACKS, generate_random_track


class TestNeuralNet(unittest.TestCase):
    """ทดสอบการทำงานของโครงข่ายประสาทเทียม"""

    def test_forward_and_batch_consistency(self) -> None:
        rng = np.random.default_rng(42)
        nets = [NeuralNet(rng=rng) for _ in range(5)]
        x = rng.normal(size=(5, 7))

        batch_out = forward_batch(nets, x)
        self.assertEqual(batch_out.shape, (5, 2))
        for i, net in enumerate(nets):
            single_out, acts = net.forward_with_activations(x[i])
            np.testing.assert_allclose(batch_out[i], single_out, atol=1e-10)
            self.assertEqual(len(acts), 4)

    def test_save_and_load_json(self) -> None:
        rng = np.random.default_rng(7)
        net = NeuralNet(rng=rng)
        x = rng.normal(size=(7,))
        expected = net.forward(x)

        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "brain.json"
            net.save_json(p, metadata={"track": "สนามทดสอบ", "fitness": 123.4})
            loaded, meta = NeuralNet.load_json(p)

        np.testing.assert_allclose(loaded.forward(x), expected, atol=1e-12)
        self.assertEqual(meta["track"], "สนามทดสอบ")

    def test_crossover_and_mutate(self) -> None:
        rng = np.random.default_rng(99)
        a = NeuralNet(rng=rng)
        b = NeuralNet(rng=rng)
        child = NeuralNet.crossover(a, b, rng)
        before = [w.copy() for w in child.weights]
        child.mutate(rate=0.5, sigma=0.3, rng=rng)
        changed = any(not np.allclose(w0, w1) for w0, w1 in zip(before, child.weights))
        self.assertTrue(changed)


class TestPhysicsAndTracks(unittest.TestCase):
    """ทดสอบฟิสิกส์ เลเซอร์ Raycast และความถูกต้องของสนามแข่ง"""

    def test_preset_tracks_valid(self) -> None:
        for name, factory in PRESET_TRACKS.items():
            track = factory()
            self.assertEqual(track.name, name)
            self.assertGreater(len(track.walls), 20)
            self.assertGreater(len(track.checkpoints), 8)
            dist = min_distance_to_walls(np.array([track.start_pos]), track.walls)[0]
            self.assertGreater(dist, 25.0, f"จุดสตาร์ทของสนาม {name} ใกล้กำแพงเกินไป: {dist}")

    def test_random_track_generator(self) -> None:
        track = generate_random_track(seed=123)
        dist = min_distance_to_walls(np.array([track.start_pos]), track.walls)[0]
        self.assertGreater(dist, 20.0)

    def test_raycast_hits_wall(self) -> None:
        walls = np.array([[50.0, -20.0, 50.0, 20.0]], dtype=np.float64)
        pos = np.array([[0.0, 0.0]], dtype=np.float64)
        ang = np.array([0.0], dtype=np.float64)
        dists, hits = cast_rays_batch(pos, ang, walls)
        # ลำแสงตรงกลาง (ดัชนี 2, มุม 0 องศา) ต้องชนกำแพง x=50 ที่ระยะ 50 พอดี
        self.assertAlmostEqual(float(dists[0, 2]), 50.0, places=5)
        self.assertAlmostEqual(float(hits[0, 2, 0]), 50.0, places=5)

    def test_car_fleet_spawn_and_step(self) -> None:
        track = PRESET_TRACKS["วงรีนีออน"]()
        fleet = CarFleetState.spawn(4, track.start_pos, track.start_angle)
        fleet.sense(track.all_walls)
        actions = np.tile(np.array([0.0, 1.0]), (4, 1))
        for _ in range(10):
            fleet.step(actions, track.all_walls, track.checkpoints)
        self.assertTrue(np.all(fleet.alive))
        self.assertGreater(float(np.mean(fleet.speed)), 1.0)


class TestEvolution(unittest.TestCase):
    """ทดสอบระบบวิวัฒนาการข้ามรุ่น"""

    def test_headless_evolution_progress(self) -> None:
        track = PRESET_TRACKS["วงรีนีออน"]()
        evo = EvolutionManager(pop_size=16, elite_count=3, seed=42)
        evo.spawn_fleet(track)
        s1 = evo.run_headless_generation(track)
        s2 = evo.run_headless_generation(track)
        self.assertEqual(s1.generation, 1)
        self.assertEqual(s2.generation, 2)
        self.assertEqual(len(evo.history), 2)
        self.assertGreater(evo.best_fitness_ever, 0.0)


if __name__ == "__main__":
    unittest.main()
