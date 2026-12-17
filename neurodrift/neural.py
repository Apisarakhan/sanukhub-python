"""โครงข่ายประสาทเทียม (MLP) แบบ Pure-NumPy สำหรับ AI ขับรถแข่ง"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import numpy as np

# โครงสร้างเครือข่ายเริ่มต้น: 7 อินพุต -> 10 ซ่อน -> 8 ซ่อน -> 2 เอาต์พุต
DEFAULT_TOPOLOGY: tuple[int, ...] = (7, 10, 8, 2)


class NeuralNet:
    """โครงข่ายประสาทเทียมแบบ Feed-forward ใช้ฟังก์ชันกระตุ้น tanh"""

    def __init__(
        self,
        topology: tuple[int, ...] = DEFAULT_TOPOLOGY,
        weights: list[np.ndarray] | None = None,
        biases: list[np.ndarray] | None = None,
        rng: np.random.Generator | None = None,
    ) -> None:
        self.topology = tuple(topology)
        if rng is None:
            rng = np.random.default_rng()

        if weights is not None and biases is not None:
            self.weights = [np.array(w, dtype=np.float64, copy=True) for w in weights]
            self.biases = [np.array(b, dtype=np.float64, copy=True) for b in biases]
        else:
            # สุ่มค่าน้ำหนักเริ่มต้นแบบปรับสเกลตามจำนวนอินพุต
            self.weights = []
            self.biases = []
            for fan_in, fan_out in zip(self.topology[:-1], self.topology[1:]):
                scale = np.sqrt(1.0 / fan_in)
                self.weights.append(rng.normal(0.0, scale, size=(fan_in, fan_out)))
                self.biases.append(rng.normal(0.0, 0.25, size=(fan_out,)))

    def forward(self, x: np.ndarray) -> np.ndarray:
        """คำนวณผลลัพธ์จากอินพุต 1 มิติ"""
        a = np.asarray(x, dtype=np.float64)
        for w, b in zip(self.weights, self.biases):
            a = np.tanh(a @ w + b)
        return a

    def forward_with_activations(self, x: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
        """คำนวณผลลัพธ์พร้อมค่า Activation ทุกชั้น เพื่อนำไปแสดงผลบนหน้าจอ"""
        a = np.asarray(x, dtype=np.float64)
        activations = [a.copy()]
        for w, b in zip(self.weights, self.biases):
            a = np.tanh(a @ w + b)
            activations.append(a.copy())
        return a, activations

    def clone(self) -> NeuralNet:
        """คัดลอกสมอง AI เป็นอ็อบเจกต์ใหม่"""
        return NeuralNet(
            topology=self.topology,
            weights=self.weights,
            biases=self.biases,
        )

    @classmethod
    def crossover(
        cls,
        parent_a: NeuralNet,
        parent_b: NeuralNet,
        rng: np.random.Generator,
    ) -> NeuralNet:
        """ผสมพันธุ์ยีน (Uniform Crossover) ระหว่างสมองพ่อแม่สองตัว"""
        if parent_a.topology != parent_b.topology:
            raise ValueError("โครงสร้างเครือข่ายของพ่อแม่ต้องตรงกันจึงจะผสมพันธุ์ได้")

        child_w = []
        child_b = []
        for wa, wb, ba, bb in zip(
            parent_a.weights, parent_b.weights, parent_a.biases, parent_b.biases
        ):
            w_mask = rng.random(wa.shape) < 0.5
            b_mask = rng.random(ba.shape) < 0.5
            child_w.append(np.where(w_mask, wa, wb))
            child_b.append(np.where(b_mask, ba, bb))

        return cls(topology=parent_a.topology, weights=child_w, biases=child_b)

    def mutate(
        self,
        rate: float = 0.15,
        sigma: float = 0.35,
        rng: np.random.Generator | None = None,
    ) -> None:
        """กลายพันธุ์น้ำหนักแบบเกาส์เซียน และสุ่มรีเซ็ตบางจุดเพื่อหนีจุดอิ่มตัว"""
        if rng is None:
            rng = np.random.default_rng()

        for w in self.weights:
            mask = rng.random(w.shape) < rate
            noise = rng.normal(0.0, sigma, size=w.shape)
            w += mask * noise
            # สุ่มรีเซ็ตค่าน้ำหนักส่วนน้อยเพื่อช่วยค้นหาเส้นทางใหม่
            reset_mask = rng.random(w.shape) < (rate * 0.05)
            if np.any(reset_mask):
                w[reset_mask] = rng.normal(0.0, 0.8, size=int(np.sum(reset_mask)))
            np.clip(w, -4.0, 4.0, out=w)

        for b in self.biases:
            mask = rng.random(b.shape) < rate
            noise = rng.normal(0.0, sigma * 0.7, size=b.shape)
            b += mask * noise
            np.clip(b, -3.0, 3.0, out=b)

    def to_dict(self) -> dict:
        """แปลงโครงข่ายเป็น Dictionary สำหรับบันทึก JSON"""
        return {
            "topology": list(self.topology),
            "weights": [w.tolist() for w in self.weights],
            "biases": [b.tolist() for b in self.biases],
        }

    @classmethod
    def from_dict(cls, data: dict) -> NeuralNet:
        """สร้างโครงข่ายจาก Dictionary"""
        return cls(
            topology=tuple(data["topology"]),
            weights=[np.asarray(w, dtype=np.float64) for w in data["weights"]],
            biases=[np.asarray(b, dtype=np.float64) for b in data["biases"]],
        )

    def save_json(self, path: str | Path, metadata: dict | None = None) -> Path:
        """บันทึกสมอง AI ลงไฟล์ JSON"""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = self.to_dict()
        if metadata:
            payload["metadata"] = metadata
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return target

    @classmethod
    def load_json(cls, path: str | Path) -> tuple[NeuralNet, dict]:
        """โหลดสมอง AI จากไฟล์ JSON"""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        net = cls.from_dict(data)
        return net, data.get("metadata", {})


def forward_batch(nets: Iterable[NeuralNet], inputs: np.ndarray) -> np.ndarray:
    """ประมวลผลโครงข่ายทั้งฝูงพร้อมกันในครั้งเดียวด้วย NumPy (Vectorized)"""
    net_list = list(nets)
    if not net_list:
        return np.empty((0, 0), dtype=np.float64)

    a = np.asarray(inputs, dtype=np.float64)
    num_layers = len(net_list[0].weights)
    for layer_idx in range(num_layers):
        w_stack = np.stack([n.weights[layer_idx] for n in net_list], axis=0)
        b_stack = np.stack([n.biases[layer_idx] for n in net_list], axis=0)
        a = np.tanh(np.einsum("ni,nij->nj", a, w_stack) + b_stack)
    return a
