"""ชุดทดสอบอย่างง่ายสำหรับ Sanuk Hub เวอร์ชันเข้าใจง่าย"""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest

from sanuk_hub.app import SanukHubApp
from sanuk_hub.games.rps import check_winner
from sanuk_hub.storage import load_quiz_questions, load_scores, save_high_score


class TestSanukSimple(unittest.TestCase):
    """ทดสอบระบบหลักของ Sanuk Hub"""

    def test_load_quiz_txt(self) -> None:
        questions = load_quiz_questions()
        self.assertGreaterEqual(len(questions), 5)
        for q in questions:
            self.assertEqual(len(q["choices"]), 4)
            self.assertIn(q["answer"], (0, 1, 2, 3))

    def test_save_and_load_scores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            score_file = Path(tmp) / "scores.txt"
            best1, is_new1 = save_high_score("rps", 5, file_path=score_file)
            self.assertEqual(best1, 5)
            self.assertTrue(is_new1)

            best2, is_new2 = save_high_score("rps", 3, file_path=score_file)
            self.assertEqual(best2, 5)
            self.assertFalse(is_new2)

            scores = load_scores(file_path=score_file)
            self.assertEqual(scores["rps"], 5)

    def test_rps_rules(self) -> None:
        self.assertEqual(check_winner("ค้อน", "กรรไกร"), "ชนะ")
        self.assertEqual(check_winner("ค้อน", "กระดาษ"), "แพ้")
        self.assertEqual(check_winner("ค้อน", "ค้อน"), "เสมอ")

    def test_gui_switch_pages(self) -> None:
        root = tk.Tk()
        try:
            app = SanukHubApp(root)
            for key in ("rps", "guess", "quiz"):
                app.open_game(key)
                root.update_idletasks()
                app.show_home()
                root.update_idletasks()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
