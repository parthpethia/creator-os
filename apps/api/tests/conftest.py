import sys
from pathlib import Path

# Ensure app module is importable in tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
