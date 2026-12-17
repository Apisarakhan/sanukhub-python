"""จุดเริ่มต้นโปรแกรม Sanuk Hub"""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sanuk_hub.app import launch_sanuk_hub

if __name__ == "__main__":
    launch_sanuk_hub()
