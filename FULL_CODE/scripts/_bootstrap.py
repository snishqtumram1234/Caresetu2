"""Put FULL_CODE/ on sys.path so scripts can `import caresetu` from any working directory."""

import sys
from pathlib import Path

FULL_CODE = Path(__file__).resolve().parents[1]
if str(FULL_CODE) not in sys.path:
    sys.path.insert(0, str(FULL_CODE))
