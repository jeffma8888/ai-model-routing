"""The registry every pin on the shipped data routes on (row P2c1).

tests/pinned_models.json is model_routing/data/models.json as 128b204 (v1.770) left it, byte for
byte. A pin of decisions on the shipped data shows that a feature left unset keeps every decision's
bytes; it guards code, and a price is data, so it routes on this copy and a price refresh of the
packaged file (rows P2c, P3 and PRICE2) moves none of them. tests/test_pinned_registry.py states how
the copy differs from the packaged file, and tests/test_price_moved_gate.py reruns the pin files with
every packaged price moved (tests/moved_price.py).
"""

from pathlib import Path

PINNED_MODELS = Path(__file__).resolve().with_name("pinned_models.json")
# sha256 of tests/pinned_models.json, the packaged file's at 128b204 to 044f2d5
PINNED_MODELS_SHA256 = "16dda6f58ede5d088704fd77bd45fa37046443c97936342a260d9a1e27109676"
