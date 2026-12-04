# /// script
# requires-python = ">=3.11"
# dependencies = ["beautifulsoup4", "markdownify", "pillow"]
# ///
"""Convert a Blogger Takeout feed.atom into Jekyll (Chirpy) posts.

Usage:
    uv run --script tools/blogger_import.py <feed.atom> <site_root> [--blog-host HOST] [--tz ZONE]

The blog host and time zone default to the settings.csv next to feed.atom.

Writes LIVE posts to _posts/, DRAFT posts to _drafts/, comments are skipped.
Images hosted on Blogger are downloaded at original size to
assets/img/posts/<slug>/ and referenced via Chirpy's `media_subpath`.
"""

import argparse
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup, Comment, NavigableString
from markdownify import MarkdownConverter
from PIL import Image

NS = {"a": "http://www.w3.org/2005/Atom", "b": "http://schemas.google.com/blogger/2018"}
BLOGGER_IMG = re.compile(r"^https?://([^/]*\.)?(googleusercontent\.com|bp\.blogspot\.com|blogger\.com)/")
SIZE_SEG = re.compile(r"/(s\d+(-h)?|w\d+-h\d+[^/]*)/(?=[^/]+$)")

# Dead Flash TED players -> current TED embed slugs (matched on the flashvars talk id).
TED_TALKS = {
    "BillGates_2009": "bill_gates_mosquitos_malaria_and_education",
    "TimJackson_2010G": "tim_jackson_an_economic_reality_check",
}


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def iframe(src, title):
    return (
        f'<iframe class="embed-video" loading="lazy" src="{src}" title="{title}" '
        'frameborder="0" allow="fullscreen; picture-in-picture" allowfullscreen></iframe>'
    )


class Converter(MarkdownConverter):
    def convert_img(self, el, text, parent_tags):
        src = el.get("src", "")
        alt = (el.get("alt") or "").replace("]", "")
        attrs = []
        if el.get("data-float"):
            attrs.append("." + el["data-float"])
        if el.get("data-w"):
            attrs.append(f'w="{el["data-w"]}" h="{el["data-h"]}"')
        ial = "{: " + " ".join(attrs) + " }" if attrs else ""
        return f"![{alt}]({src}){ial}"


class Importer:
    def __init__(self, site, blog_host, tz):
        self.site = site
        self.blog_host = blog_host
        self.tz = tz
        self.downloads = 0
        self.failures = []

    # ---- images -------------------------------------------------------
    def fetch_image(self, url, slug, used):
        full = SIZE_SEG.sub("/s0/", url)
        name = urllib.parse.unquote(url.rsplit("/", 1)[-1]).replace("+", "-")
        stem, dot, ext = name.rpartition(".")
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", stem or name).strip("-_") or "image"  # Jekyll skips _files
        ext = ext.lower() if dot else "jpg"
        name = f"{stem}.{ext}"
        n = 1
        while name in used and used[name] != full:
            n += 1
            name = f"{stem}-{n}.{ext}"
        used[name] = full
        dest = self.site / "assets/img/posts" / slug / name
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                req = urllib.request.Request(full, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    dest.write_bytes(r.read())
                self.downloads += 1
                time.sleep(0.2)
            except Exception as e:  # keep going; report at the end
                self.failures.append((slug, full, str(e)))
                return url
        return name

    def display_size(self, img, src, slug):
        """Size the image as Blogger showed it: explicit width, else the /sNNN/ thumbnail box."""
        path = self.site / "assets/img/posts" / slug / img["src"]
        if not path.exists():
            return None
        nw, nh = Image.open(path).size
        style = (img.get("style") or "").replace(" ", "")
        w = re.search(r"(?:^|;)width:(\d+)px", style)
        w = int(w.group(1)) if w else int(img["width"]) if str(img.get("width", "")).isdigit() else None
        if not w:
            box = re.search(r"/s(\d+)(?:-h)?/[^/]+$", src)
            box = min(int(box.group(1)), 800) if box else 400
            w = round(nw * min(1, box / max(nw, nh)))
        return w, round(nh * w / nw)

    # ---- html cleanup -------------------------------------------------
    def float_of(self, el):
        for node in (el, el.parent):
            style = (node.get("style") or "").replace(" ", "").lower() if node else ""
            m = re.search(r"float:(left|right)", style)
            if m:
                return m.group(1)
            if node and node.get("align") in ("left", "right"):
                return node["align"]
        return None

    def internal_href(self, href):
        p = urllib.parse.urlparse(href)
        if not p.netloc.endswith(self.blog_host):
            return None
        if m := re.match(r"^/(\d{4}/\d{2}/[^/]+\.html)$", p.path):
            path = "/" + m.group(1)
        elif m := re.match(r"^/search/label/(.+)$", p.path):
            path = f"/tags/{slugify(urllib.parse.unquote(m.group(1)))}/"
        else:
            path = "/"
        return "{{ '" + path + "' | relative_url }}"

    def to_markdown(self, html, slug):
        soup = BeautifulSoup(html, "html.parser")
        raw = []

        def stash(el, block):
            raw.append(block)
            el.replace_with(NavigableString(f"RAWBLOCK{len(raw) - 1}X"))

        for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
            c.extract()
        for el in soup.find_all(["input", "script", "style"]):
            el.decompose()
        for el in soup.find_all(id="refHTML"):
            el.decompose()
        for el in soup.find_all(lambda t: ":" in t.name):  # MS Word st1:/o: junk
            el.unwrap()

        for obj in soup.find_all("object"):
            m = re.search(r"/talks/(?:embed|dynamic)/([A-Za-z0-9_]+?)-", str(obj))
            ted = TED_TALKS.get(m.group(1)) if m else None
            if ted:
                stash(obj, iframe(f"https://embed.ted.com/talks/{ted}", "TED Talk"))
            else:
                print(f"  warn: unhandled <object> in {slug}", file=sys.stderr)
                obj.decompose()
        for fr in soup.find_all("iframe"):
            src = fr.get("src", "")
            if m := re.search(r"vimeo\.com/video/(\d+)", src):
                stash(fr, iframe(f"https://player.vimeo.com/video/{m.group(1)}", "Vimeo video"))
            else:
                stash(fr, iframe(src.replace("http://", "https://"), "Embedded video"))

        used = {}
        for img in soup.find_all("img"):
            src = img.get("src", "")
            if BLOGGER_IMG.match(src):
                fl = self.float_of(img)
                img["src"] = self.fetch_image(src, slug, used)
                if fl:
                    img["data-float"] = fl
                if size := self.display_size(img, src, slug):
                    img["data-w"], img["data-h"] = size
            a = img.parent
            if a and a.name == "a" and BLOGGER_IMG.match(a.get("href", "")):
                a.unwrap()  # Chirpy adds its own lightbox link

        for a in soup.find_all("a", href=True):
            if new := self.internal_href(a["href"]):
                a["href"] = new

        for span in soup.find_all(["span", "font", "div"]):
            style = (span.get("style") or "").replace(" ", "").lower()
            if span.name == "span" and "font-weight:bold" in style:
                span.name = "strong"
                span.attrs = {}
            elif span.name == "span" and "font-style:italic" in style:
                span.name = "em"
                span.attrs = {}
            elif span.name == "div":
                span.insert_before(NavigableString("PARABREAKX"))
                span.insert_after(NavigableString("PARABREAKX"))
                span.unwrap()
            else:
                span.unwrap()

        md = Converter(heading_style="ATX", bullets="-", escape_misc=False).convert_soup(soup)

        # Blogger separated paragraphs with <br><br>; turn runs of hard breaks into paragraphs.
        md = re.sub(r"(?:[ \t]*PARABREAKX[ \t]*)+", "\n\n", md)
        md = re.sub(r"(?:[ \t]*  \n){2,}", "\n\n", md)
        md = re.sub(r"(?:[ \t]*  \n)+(\n|$)", r"\n\1", md)
        for i, block in enumerate(raw):
            md = md.replace(f"RAWBLOCK{i}X", f"\n\n{block}\n\n")
        md = "\n".join(line.rstrip() if not line.endswith("  ") or not line.strip() else line
                       for line in md.split("\n"))
        md = re.sub(r"\n{3,}", "\n\n", md).strip()
        return md + "\n", bool(used)

    # ---- posts --------------------------------------------------------
    def write(self, entry):
        get = lambda tag: (entry.find(tag, NS).text or "").strip() if entry.find(tag, NS) is not None else ""
        status = get("b:status")
        title = get("a:title") or "Untitled"
        published = datetime.fromisoformat(get("a:published").replace("Z", "+00:00")).astimezone(self.tz)
        updated = datetime.fromisoformat(get("a:updated").replace("Z", "+00:00")).astimezone(self.tz)
        filename = get("b:filename")
        slug = Path(filename).stem if filename else slugify(title)
        tags = [c.get("term") for c in entry.findall("a:category", NS) if c.get("term")]

        body, has_images = self.to_markdown(get("a:content"), slug)

        fm = {
            "title": title,
            "date": published.strftime("%Y-%m-%d %H:%M:%S %z"),
        }
        if (updated - published).days >= 1:
            fm["last_modified_at"] = updated.strftime("%Y-%m-%d %H:%M:%S %z")
        fm["tags"] = tags
        if has_images:
            fm["media_subpath"] = f"/assets/img/posts/{slug}"
        if filename:
            fm["blogger_url"] = f"https://{self.blog_host}{filename}"

        lines = ["---"]
        for k, v in fm.items():
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
        lines += ["---", "", body]

        if status == "LIVE":
            out = self.site / "_posts" / f"{published:%Y-%m-%d}-{slug}.md"
        else:
            out = self.site / "_drafts" / f"{slug}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8")
        return status, filename, f"/{published:%Y/%m}/{slug}.html"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed")
    ap.add_argument("site")
    ap.add_argument("--blog-host")
    ap.add_argument("--tz")
    args = ap.parse_args()

    settings_csv = Path(args.feed).with_name("settings.csv")
    settings = next(csv.DictReader(settings_csv.open(encoding="utf-8"))) if settings_csv.exists() else {}
    blog_host = args.blog_host or f"{settings['blog_subdomain']}.blogspot.com"
    tz = ZoneInfo(args.tz or settings["blog_time_zone"])
    print(f"blog: {blog_host}, time zone: {tz}")

    root = ET.parse(args.feed).getroot()
    imp = Importer(Path(args.site), blog_host, tz)
    counts = {}
    mismatched = []
    for entry in root.findall("a:entry", NS):
        if entry.find("b:type", NS).text != "POST":
            continue  # comments
        status, filename, url = imp.write(entry)
        counts[status] = counts.get(status, 0) + 1
        if status == "LIVE" and filename != url:
            mismatched.append((filename, url))

    print(f"posts written: {counts}; images downloaded: {imp.downloads}")
    for f, u in mismatched:
        print(f"  url mismatch: blogger {f} vs jekyll {u}")
    for slug, url, err in imp.failures:
        print(f"  image failed [{slug}]: {url} ({err})")


if __name__ == "__main__":
    main()
