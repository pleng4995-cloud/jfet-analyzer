"""Export real Lab 06 charts from the analyzing engine as PNG files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fet_engine import analyze  # noqa: E402
from fet_plots import loadline_chart_png, transfer_chart_png  # noqa: E402
from fet_presets import PRESETS  # noqa: E402


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    for code in ("EE02", "EE06", "EE09"):
        result = analyze(PRESETS[code].inputs)
        if not result.plot_ready:
            raise SystemExit(f"{code} is not plot_ready: {result.errors}")
        stem = f"lab06_{code.lower()}"
        (out_dir / f"{stem}_transfer.png").write_bytes(transfer_chart_png(result))
        (out_dir / f"{stem}_loadline.png").write_bytes(loadline_chart_png(result))
        print(f"wrote outputs/{stem}_transfer.png and outputs/{stem}_loadline.png")


if __name__ == "__main__":
    main()
