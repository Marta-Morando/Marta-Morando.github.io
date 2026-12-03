"""Build a self-contained preview without modifying the published page."""
from pathlib import Path
from html.parser import HTMLParser
import base64
import mimetypes
import re

root = Path(__file__).resolve().parents[1]
source = (root / "index.html").read_text(encoding="utf-8")
preview_id = "paper-hover-preview"
css = re.search(r"<style>(.*?)</style>", source, re.S).group(1)
body = source.rsplit("<body>", 1)[1].split("</body>", 1)[0]
body = re.sub(r"<!--.*?-->", "", body, flags=re.S)

# Show the desktop arrangement within the conversation's narrower preview.
css = css.replace("(max-width: 1024px)", "(max-width: 760px)")
css = css.replace(", (orientation: portrait)", "")
css = css.replace("position: fixed;", "position: static;")

def scope_rule(match):
    selector = match.group(1).strip()
    if selector.startswith("@"):
        return selector + " {"
    return ",\n".join(
        "#" + preview_id if item.strip() in (":root", "html", "body")
        else "#" + preview_id + " " + item.strip()
        for item in selector.split(",")
    ) + " {"

css = re.sub(r"([^{}]+)\{", scope_rule, css)
css += """
#paper-hover-preview { color-scheme: light; }
#paper-hover-preview .paper-title-link {
    background-image: linear-gradient(currentColor, currentColor);
    background-position: left bottom;
    background-repeat: no-repeat;
    background-size: 0% 1px;
    padding-bottom: 2px;
    -webkit-box-decoration-break: clone;
    box-decoration-break: clone;
    transition: background-size 0.22s ease;
}
#paper-hover-preview .paper-title-link:hover,
#paper-hover-preview .paper-title-link:focus-visible {
    color: var(--link);
    text-decoration: none;
    background-size: 100% 1px;
}
@media (prefers-reduced-motion: reduce) {
    #paper-hover-preview .paper-title-link { transition: none; }
}
#paper-hover-preview .preview-citation {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font-size: 12px;
}
"""

# Existing paper titles already link to drafts; Identity has slides available.
body = body.replace(
    '<p class="entry-title">The Cost of Identity: Theory and Evidence from the Energy Labour Market</p>',
    '<a class="entry-title" href="slides/slides_identity.pdf" target="_blank" rel="noopener">The Cost of Identity: Theory and Evidence from the Energy Labour Market</a>',
)
body, title_count = re.subn(
    r'<a([^>]*?)href="((?:papers|slides)/[^\"]+)"([^>]*)>',
    lambda match: match.group(0) if 'paper-button' in match.group(0)
    else (match.group(0).replace('class="', 'class="paper-title-link ', 1)
          if 'class="' in match.group(0)
          else match.group(0).replace('<a ', '<a class="paper-title-link" ', 1)),
    body,
)

def embed_image(match):
    path = root / match.group(1)
    mime = mimetypes.guess_type(path)[0]
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'src="data:{mime};base64,{data}"'

body = re.sub(r'src="(pictures/[^\"]+)"', embed_image, body)
body = re.sub(r'href="((?:papers|slides|cv)/[^\"]+)"', r'href="https://martamorando.com/\1"', body)

# Keep the real abstract and citation content, with citations shown locally.
script = source.split("<script>", 1)[1].split("const popup =", 1)[0]
script += """
    const root = document.getElementById('paper-hover-preview');
    const button = [...root.querySelectorAll('button[onclick]')].find(button => button.getAttribute('onclick').includes(citationKey));
    const container = button.closest('article');
    const existing = container.querySelector('.preview-citation');
    if (existing) { existing.remove(); return; }
    const citation = document.createElement('pre');
    citation.className = 'preview-citation';
    citation.textContent = bibtex;
    container.appendChild(citation);
}
"""
fragment = f'<div id="{preview_id}">\n<style>\n{css}\n</style>\n{body}\n</div>\n<script>\n{script}\n</script>\n'
out = root / "output" / "red-hover-preview.html"
# The fragment is also served directly as HTML. A UTF-8 BOM makes browsers
# decode its punctuation correctly even without a document head or HTTP charset.
out.write_text(fragment, encoding="utf-8-sig")
check = out.read_text(encoding="utf-8-sig")
HTMLParser().feed(check)
assert check.count('class="paper-title-link') == 4
assert 'googletagmanager' not in check
assert '\\"' not in check and '\\n' not in check
assert out.stat().st_size < 1_000_000
print(f"Preview: {out} ({out.stat().st_size:,} bytes); 4 blue titles with animated hover underlines")
