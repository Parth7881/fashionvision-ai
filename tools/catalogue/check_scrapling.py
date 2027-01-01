"""Offline smoke check only. All product values are fictitious."""

import sys
from pathlib import Path


def main():
    target = Path(__file__).resolve().parent / ".deps"
    sys.path.insert(0, str(target))
    from scrapling.parser import Selector

    if not Path(sys.modules["scrapling"].__file__).resolve().is_relative_to(target):
        raise RuntimeError("Install the project-local parser first")
    page = Selector("""
        <article data-sku="001">
          <h2>Demo shirt</h2>
          <span data-basis="garment">99 cm</span>
        </article>
        <article data-sku="002">
          <h2>Demo trousers</h2>
          <span data-basis="body">31 in</span>
        </article>
    """)
    rows = [
        (
            node.attrib["data-sku"],
            node.css("h2::text").get(),
            node.css("span::attr(data-basis)").get(),
            node.css("span::text").get(),
            node.css(".stock::text").get(),
        )
        for node in page.css("article")
    ]
    if rows != [
        ("001", "Demo shirt", "garment", "99 cm", None),
        ("002", "Demo trousers", "body", "31 in", None),
    ]:
        raise ValueError("Row, unit, measurement basis or missing stock changed")
    print("Scrapling OK. Two local items, separate units and bases, stock unknown.")


if __name__ == "__main__":
    main()
