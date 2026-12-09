"""Check links to HTML fragments and static files in a built manual."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Document(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a" and values.get("name"):
            self.ids.add(values["name"])
        attribute = {"a": "href", "link": "href", "script": "src", "img": "src"}.get(tag)
        if attribute and values.get(attribute):
            self.links.append(values[attribute])


def check_links(root: Path) -> None:
    root = Path(root).resolve()
    documents = {path: Document(path) for path in root.rglob("*.html")}
    errors: list[str] = []
    for page, document in documents.items():
        for href in document.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            target = page
            if path:
                target = (
                    root / path.lstrip("/") if path.startswith("/") else page.parent / path
                ).resolve()
                if target.is_dir():
                    target = target / "index.html"
            fragment = unquote(url.fragment)
            if not target.is_relative_to(root) or not target.is_file():
                errors.append(f"{page.relative_to(root)}: missing file for {href}")
            elif fragment and target in documents and fragment not in documents[target].ids:
                errors.append(f"{page.relative_to(root)}: missing anchor for {href}")
    if errors:
        raise SystemExit("\n".join(sorted(set(errors))))
    print(f"Verified local files and anchors in {len(documents)} HTML pages.")
