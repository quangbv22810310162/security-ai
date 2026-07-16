import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app import SecurityAIApp


if __name__ == "__main__":
    app = SecurityAIApp()
    app.run()