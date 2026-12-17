"""ตัวช่วยอ่านคำถามจากไฟล์ .txt และบันทึกคะแนนสูงสุดแบบเข้าใจง่าย"""

from pathlib import Path

# โฟลเดอร์เก็บไฟล์ข้อมูล
DATA_DIR = Path(__file__).resolve().parent / "data"
QUIZ_FILE = DATA_DIR / "quiz_th.txt"
SCORES_FILE = DATA_DIR / "scores.txt"


def load_quiz_questions(file_path: Path = QUIZ_FILE) -> list[dict]:
    """อ่านคำถามจากไฟล์ .txt แล้วแปลงเป็น list ของ dict"""
    questions = []
    if not file_path.exists():
        return questions

    lines = file_path.read_text(encoding="utf-8").splitlines()
    for line in lines:
        text = line.strip()
        # ข้ามบรรทัดว่างและบรรทัดหมายเหตุ (#)
        if not text or text.startswith("#"):
            continue

        parts = [p.strip() for p in text.split("|")]
        if len(parts) == 6 and parts[5].isdigit():
            ans_index = int(parts[5]) - 1
            if 0 <= ans_index <= 3:
                questions.append(
                    {
                        "question": parts[0],
                        "choices": parts[1:5],
                        "answer": ans_index,
                    }
                )
    return questions


def load_scores(file_path: Path = SCORES_FILE) -> dict[str, int]:
    """อ่านคะแนนสูงสุดของทั้ง 3 เกมจากไฟล์ scores.txt"""
    scores = {"rps": 0, "guess": 0, "quiz": 0}
    if not file_path.exists():
        return scores

    for line in file_path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.strip().split("=", 1)
            if key in scores and value.isdigit():
                scores[key] = int(value)
    return scores


def save_high_score(game_key: str, new_score: int, file_path: Path = SCORES_FILE) -> tuple[int, bool]:
    """บันทึกคะแนนถ้าทำลายสถิติเดิม คืนค่า (คะแนนสูงสุด, ทำลายสถิติหรือไม่)"""
    scores = load_scores(file_path)
    old_best = scores.get(game_key, 0)

    if new_score > old_best:
        scores[game_key] = new_score
        file_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"{k}={v}" for k, v in scores.items()]
        file_path.write_text("\n".join(lines), encoding="utf-8")
        return new_score, True

    return old_best, False
