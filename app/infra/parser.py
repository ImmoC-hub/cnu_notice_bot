import re  # regex utilities
from urllib.parse import urljoin  # resolve relative URLs
from bs4 import BeautifulSoup  # HTML parser
import bleach  # HTML sanitizer

REMOVE_SELECTORS = [  # common non-content areas
    "header", "footer", "nav", "aside",
    ".menu", ".gnb", ".lnb", ".sidebar",
    ".breadcrumb", ".path", ".pagination",
    ".search", ".share", ".sns",
    ".b-pager-box", ".b-btn01", ".btn-wrap",
]

MAIN_SELECTORS = [  # likely main content containers
    "article",
    "main",
    "#jwxe_main_content",
    ".bn-view-common01-box",
    ".fr-view",
    ".content", ".contents",
]

BLOCK_TAGS = ["p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "pre"]  # block-like tags
FALLBACK_TAGS = ["div", "section", "article", "td"]  # fallback blocks

ALLOWED_TAGS = [  # safe HTML tags to keep
    "a", "img", "p", "br", "hr",
    "strong", "em", "b", "i", "u",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li",
    "pre", "code", "blockquote",
    "div", "span",
    "table", "thead", "tbody", "tr", "th", "td", "caption", "colgroup", "col",
]
ALLOWED_ATTRS = {  # safe attributes per tag
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
    "table": ["summary"],
    "th": ["colspan", "rowspan"],
    "td": ["colspan", "rowspan"],
}


def clean_text(text: str) -> str:  # normalize whitespace
    text = re.sub(r"[ ]+", " ", text)  # collapse spaces
    text = re.sub(r"\n{3,}", "\n\n", text)  # collapse newlines
    return text.strip()  # trim edges


def table_to_tsv(table) -> str:  # convert table to TSV
    rows = []  # collected rows
    for tr in table.find_all("tr"):  # iterate rows
        cells = tr.find_all(["th", "td"])  # header/data cells
        row = [c.get_text(" ", strip=True) for c in cells]  # extract cell text
        if row:  # skip empty rows
            rows.append("\t".join(row))  # join with tabs
    return "\n".join(rows).strip()  # join with newlines


def _absolute_url(base_url: str, url: str) -> str:  # normalize URLs
    if not url:  # keep empty
        return url  # return as-is
    return urljoin(base_url, url)  # resolve relative URL


def _extract_main_nodes(soup: BeautifulSoup) -> list:  # find main content nodes
    mains = []  # selected main nodes
    for sel in MAIN_SELECTORS:  # try preferred selectors
        found = soup.select(sel)  # select nodes
        found = [x for x in found if x.get_text(strip=True)]  # non-empty only
        if found:  # first match wins
            mains = found  # store matches
            break  # stop searching
    '''
    if not mains:  # fallback if nothing found
        candidates = soup.select("article, main, section, div, td")  # broad candidates
        candidates = [c for c in candidates if c.get_text(strip=True)]  # non-empty only
        candidates.sort(key=lambda x: len(x.get_text(" ", strip=True)), reverse=True)  # longest first
        mains = candidates[:3] if candidates else [soup]  # choose top or full doc
    '''
    return mains  # return chosen nodes


def _strip_common_noise(soup: BeautifulSoup) -> None:  # remove non-content nodes
    for tag in soup(["script", "style", "noscript"]):  # remove scripts/styles
        tag.decompose()  # drop tag
    for sel in REMOVE_SELECTORS:  # remove common UI areas
        for tag in soup.select(sel):  # find nodes
            tag.decompose()  # drop node


def extract_html(html: str, base_url: str) -> str:  # extract HTML with links/images
    soup = BeautifulSoup(html, "lxml")  # parse HTML
    _strip_common_noise(soup)  # clean noise
    mains = _extract_main_nodes(soup)  # pick main sections
    for node in mains:  # normalize URLs
        for a in node.select("a[href]"):  # anchor tags
            a["href"] = _absolute_url(base_url, a.get("href", ""))  # make absolute
        for img in node.select("img[src]"):  # image tags
            img["src"] = _absolute_url(base_url, img.get("src", ""))  # make absolute
    html_parts = [str(node) for node in mains]  # serialize nodes
    html = "\n".join(html_parts).strip()  # combined HTML
    return bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True)  # sanitize


def extract_text(html: str, base_url: str) -> str:  # extract plain text
    soup = BeautifulSoup(html, "lxml")  # parse HTML
    _strip_common_noise(soup)  # clean noise
    mains = _extract_main_nodes(soup)  # pick main sections
    for node in mains:  # replace links with text
        for a in node.select("a[href]"):  # anchor tags
            href = urljoin(base_url, a.get("href", ""))  # absolute URL
            anchor = a.get_text(" ", strip=True)  # anchor text
            a.replace_with(f"{anchor} ({href})" if anchor else href)  # replace anchor
    for node in mains:  # convert tables to TSV
        for table in node.find_all("table"):  # table tags
            tsv = table_to_tsv(table)  # table as TSV
            if tsv:  # only if content
                pre = soup.new_tag("pre")  # preformatted block
                pre.string = tsv  # set TSV text
                table.replace_with(pre)  # replace table
    parts = []  # collected block texts
    for node in mains:  # extract block text
        blocks = node.find_all(BLOCK_TAGS)  # primary blocks
        if not blocks:  # fallback if none
            blocks = node.find_all(FALLBACK_TAGS)  # fallback blocks
        for b in blocks:  # iterate blocks
            t = b.get_text(" ", strip=True)  # block text
            if t:  # skip empty
                parts.append(t)  # add text
    deduped = []  # de-duplicated blocks
    for p in parts:  # remove consecutive duplicates
        if not deduped or p != deduped[-1]:  # compare with last
            deduped.append(p)  # add if new
    text = "\n\n".join(deduped) if deduped else soup.get_text(" ", strip=True)  # join blocks
    return clean_text(text)  # normalize whitespace
