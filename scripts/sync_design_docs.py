"""Refresh docs/design/ from the live Google Docs.

Exports each design doc as Markdown (the docs are viewable by link), moves the
embedded images into docs/design/images/ and adds a note pointing back to the
Google Doc, which stays the version JPL reviews and comments on.
"""
import base64
import datetime
import pathlib
import re
import urllib.request

DOCS = {
    "verification-and-cost-guardrails": (
        "1LTZLziI5iay0HXWG8FHnCAGJkuCL1EKpJ0TypWE2tmA",
        ["verification-system-context", "verification-job-lifecycle", "verification-spring-plan"],
    ),
    "volunteer-worker": ("1OAv1qhtwZrV3f_10yj3ARpHtNeTXjhmpcTk6BKKKOVA", ["worker-lifecycle"]),
    "contributor-dashboard": ("1B_xMWYwymElWIw6pTAkHJABPw8Xt2Ow5lyMqB_LTRos", []),
}
OUT = pathlib.Path("docs/design")
NOTE = (
    "> Snapshot of the [Google Doc]({url}) as of {date}. The Google Doc is the live version "
    "that JPL reviews and comments on, so edit it there and refresh this copy with the "
    "Sync design docs workflow.\n"
)
IMAGE_DEF = re.compile(r"^\[(image\d+)\]: <data:image/(\w+);base64,([^>]+)>\s*$", re.M)
IMAGE_REF = re.compile(r"!\[([^\]]*)\]\[(image\d+)\]")
BOLD_HEADING = re.compile(r"^(#{1,6}) \*\*(.+?)\*\*\s*$", re.M)


def export(doc_id):
    url = f"https://docs.google.com/document/d/{doc_id}/export?format=md"
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read().decode("utf-8")


def convert(name, doc_id, image_names, date):
    text = export(doc_id)
    images = {}

    def take(match):
        images[match.group(1)] = (match.group(2), match.group(3))
        return ""

    text = IMAGE_DEF.sub(take, text)
    paths = {}
    for i, key in enumerate(sorted(images, key=lambda k: int(k[5:]))):
        ext, data = images[key]
        stem = image_names[i] if i < len(image_names) else f"{name}-{key}"
        path = OUT / "images" / f"{stem}.{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(data))
        paths[key] = f"images/{stem}.{ext}"

    def ref(match):
        alt = match.group(1) or pathlib.Path(paths[match.group(2)]).stem.replace("-", " ")
        return f"![{alt}]({paths[match.group(2)]})"

    text = IMAGE_REF.sub(ref, text)
    text = BOLD_HEADING.sub(r"\1 \2", text)
    lines = text.split("\n")
    title = next(i for i, line in enumerate(lines) if line.startswith("# "))
    url = f"https://docs.google.com/document/d/{doc_id}/edit"
    lines.insert(title + 1, "\n" + NOTE.format(url=url, date=date))
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip() + "\n"
    (OUT / f"{name}.md").write_text(text, encoding="utf-8")
    print(f"{name}.md: {len(text)} chars, {len(paths)} images")


def main():
    date = datetime.date.today().strftime("%b %-d, %Y")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (doc_id, image_names) in DOCS.items():
        convert(name, doc_id, image_names, date)


if __name__ == "__main__":
    main()
