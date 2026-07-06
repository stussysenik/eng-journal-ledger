"""Submodule import shim.

Puts the vendored cc-config engine on ``sys.path`` so ``import cc_shared`` and
``from parsers import ...`` resolve to the single pinned source of truth. Fails
loudly (not silently) if the submodule was never initialised.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CC_ROOT = REPO_ROOT / "external" / "cc-config"

if not (CC_ROOT / "cc_shared.py").exists():
    raise SystemExit(
        "cc-config submodule missing at external/cc-config — run:\n"
        "    git submodule update --init external/cc-config"
    )

if str(CC_ROOT) not in sys.path:
    sys.path.insert(0, str(CC_ROOT))
