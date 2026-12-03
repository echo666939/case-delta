"""Build the downloadable, offline browser workspace using only Python."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from case_delta import compare, write_report
from case_delta_data import CREDIT, load_demo
from case_delta_html import PAGE, html_report


def build(output: Path) -> None:
    if output.suffix.lower() != ".html":
        raise ValueError("choose an output filename ending in .html")
    source = ROOT / "browser"
    if output.resolve() == (source / "index.html").resolve():
        raise ValueError("choose a destination other than the source template")
    before, after = load_demo()
    demo = html_report(compare(before, after), "Aya Expanse 8B", "Aya Expanse 32B", CREDIT)
    assets = json.dumps({"template": PAGE.template, "demo": demo,
                         "demoPassed": [i for i, passed in after.items() if passed]}, ensure_ascii=True)
    assets = assets.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = (source / "index.html").read_text(encoding="utf-8")
    for marker, value in (("LICENSE", "<!--\n" + (ROOT / "LICENSE").read_text(encoding="utf-8") + "-->"),
                          ("DATA", assets), ("PARSER", (source / "compare.js").read_text(encoding="utf-8")),
                          ("UI", (source / "ui.js").read_text(encoding="utf-8"))):
        page = page.replace(f"<!--{marker}-->", value)
    write_report(output, page.rstrip("\n"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
