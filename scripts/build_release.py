"""Build the portable Case Delta executable with stock Python."""

import argparse
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "case_delta.py", "case_delta_lm_eval.py", "case_delta_html.py", "case_delta_protection.py",
    "case_delta_data/__init__.py", "case_delta_data/paired.csv",
    "case_delta_data/README.md", "LICENSE",
)
ENTRYPOINT = b"""import sys
from case_delta import main

sys.stdout.reconfigure(encoding="utf-8")
raise SystemExit(main())
"""


def build(output: Path) -> None:
    if output.suffix != ".pyz":
        raise ValueError("choose an output filename ending in .pyz")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        archive_path = Path(temp, "app.pyz")
        with zipfile.ZipFile(archive_path, "w") as archive:
            # Explicit names, timestamps and permissions keep builds reproducible.
            for name in ("__main__.py", *FILES):
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                contents = ENTRYPOINT if name == "__main__.py" else (ROOT / name).read_bytes()
                archive.writestr(entry, contents)
        archive_path.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
