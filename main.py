"""จุดเริ่มต้นโปรแกรม NeuroDrift (รองรับทั้งโหมด GUI และ CLI แบบไม่แสดงหน้าต่าง)"""

from __future__ import annotations

import argparse
from pathlib import Path

from neurodrift.evolution import EvolutionManager
from neurodrift.tracks import PRESET_TRACKS, TRACK_ALIASES, generate_random_track


def run_headless_cli(track_name: str, generations: int, save_path: str | None) -> None:
    """รันการฝึก AI ผ่าน Command Line แล้วบันทึกสมองที่เก่งที่สุด (ถ้ากำหนด)"""
    resolved_name = TRACK_ALIASES.get(track_name, track_name)
    track_fn = PRESET_TRACKS.get(resolved_name)
    track = track_fn() if track_fn is not None else generate_random_track()

    evo = EvolutionManager(pop_size=40, elite_count=4, mutation_rate=0.16)
    evo.spawn_fleet(track)

    print(f"NeuroDrift โหมดฝึกด่วน (Headless) | สนาม: {track.name} | จำนวนรุ่น: {generations}")
    for _ in range(generations):
        stats = evo.run_headless_generation(track)
        print(
            f"  รุ่น {stats.generation:3d} | สูงสุด: {stats.best_fitness:7.1f} "
            f"| เฉลี่ย: {stats.avg_fitness:6.1f} | ผ่านจุด: {stats.best_checkpoints:3d} "
            f"| รอบ: {stats.best_laps}"
        )

    if save_path:
        out = evo.best_genome_ever.save_json(
            Path(save_path),
            metadata={
                "track": track.name,
                "generation": generations,
                "fitness": round(evo.best_fitness_ever, 2),
                "laps": evo.best_laps_ever,
            },
        )
        print(f"บันทึกสมอง AI ที่ดีที่สุดไว้ที่ -> {out}")


def main() -> None:
    """แยกวิเคราะห์อาร์กิวเมนต์และเปิดใช้งานโปรแกรม"""
    parser = argparse.ArgumentParser(
        description="NeuroDrift: ห้องทดลองฝึก AI ขับรถแข่งด้วย Neuroevolution"
    )
    parser.add_argument(
        "--headless",
        type=int,
        default=0,
        metavar="จำนวนรุ่น",
        help="ฝึก AI แบบไม่เปิดหน้าต่างตามจำนวนรุ่นที่ระบุ",
    )
    parser.add_argument(
        "--track",
        type=str,
        default="ไซเบอร์เซอร์กิต",
        help=f"ชื่อสนาม ({', '.join(PRESET_TRACKS.keys())}, หรือ สุ่ม)",
    )
    parser.add_argument(
        "--save",
        type=str,
        default=None,
        help="พาธไฟล์ JSON สำหรับบันทึกสมองแชมเปี้ยนหลังจบการฝึก",
    )
    args = parser.parse_args()

    if args.headless > 0:
        run_headless_cli(args.track, args.headless, args.save)
    else:
        from neurodrift.ui import launch_app

        launch_app()


if __name__ == "__main__":
    main()
