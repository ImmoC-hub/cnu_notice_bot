import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin,unquote_to_bytes
from config import settings
from models import Notice
import base64
import re
import binascii
import threading
import time

# plus.cnu.ac.kr 같은 학교 서버는 첫 응답까지 15~20초가 걸릴 때가 있다.
# (연결 대기, 응답 대기) 를 따로 두어 응답만 넉넉히 기다리고,
# 그래도 실패하면 사이트를 통째로 건너뛰지 않도록 몇 번 더 시도한다.
REQUEST_TIMEOUT = (10, 40)
REQUEST_TRIES = 3
RETRY_BACKOFF = 2  # 재시도 간격(초). 시도할수록 2초, 4초로 늘어난다.

# 세션을 재사용하면 연결(TLS 포함)을 다시 맺지 않아 재시도가 훨씬 빨리 끝난다.
# requests.Session은 스레드 안전이 보장되지 않아 스레드마다 하나씩 둔다.
_local = threading.local()


def _get_session() -> requests.Session:
    session = getattr(_local, "session", None)
    if session is None:
        session = requests.Session()
        _local.session = session
    return session


def request_get(url: str, headers: dict | None = None, *, timeout=REQUEST_TIMEOUT):
    """GET 요청. 타임아웃/연결 끊김이면 REQUEST_TRIES번까지 다시 시도한다."""
    session = _get_session()
    last_exc: Exception | None = None

    for attempt in range(1, REQUEST_TRIES + 1):
        try:
            response = session.get(
                url, headers=headers or settings.request_headers, timeout=timeout
            )
            response.raise_for_status()
            return response
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_exc = exc
            if attempt < REQUEST_TRIES:
                wait = RETRY_BACKOFF * attempt
                print(f"[재시도 {attempt}/{REQUEST_TRIES - 1}] 응답이 없어 {wait}초 후 다시 시도합니다: {url}")
                time.sleep(wait)

    raise last_exc


def fetch_html(url:str):
    try:
        response = request_get(url)
        response.encoding = response.apparent_encoding
        return response.text
    except Exception as exc:
        raise Exception(f"fetch_html 중 오류 발생!!\n에러 메세지: {exc}")


# javascript:goBbsView('6200') / javascript:fn_view("123") 같은 링크에서 인자 추출
JS_HREF_ARG_RE = re.compile(r"""^javascript:.*?\(\s*['"]([^'"]+)['"]""", re.IGNORECASE)


def build_notice_url(href: str, list_url: str, detail_url_template: str | None) -> str | None:
    """목록의 href를 실제로 요청 가능한 URL로 바꾼다.

    링크가 javascript:함수('키') 형태인 게시판은 urljoin으로는 열 수 없으므로,
    사이트에 등록된 detail_url_template의 {id} 자리에 키를 넣어 URL을 만든다.
    """
    href = (href or "").strip().replace("amp;", "")
    if not href:
        return None

    if not href.lower().startswith("javascript:"):
        return urljoin(list_url, href)

    if not detail_url_template:
        return None

    m = JS_HREF_ARG_RE.match(href)
    if not m:
        return None

    return detail_url_template.replace("{id}", m.group(1))


def get_current(list_url:str, list_date_key:str, detail_url_template:str|None=None)->list[Notice]:

    html = fetch_html(list_url)
    frag = BeautifulSoup(html,"lxml")

    table = frag.select_one("tbody")
    items=[]
    skipped = 0

    for row in table.select("tr"):

        a = row.select_one("a[href]")
        d = row.select_one(list_date_key)

        if not a :
            print("제목&URL 파싱 실패!")
            continue
        elif not d :
            print("날짜 파싱 실패!")
            continue

        title = a.get_text(" ",strip=True)
        date = d.get_text(" ",strip=True)
        url = build_notice_url(a.get("href",""), list_url, detail_url_template)

        if not url:
            skipped += 1
            continue

        items.append(
            Notice(
                site_url=list_url,
                url=url,
                title=title,
                date=date
            )
        )

    if skipped:
        print(f"링크를 URL로 만들 수 없어 건너뛴 공지 {skipped}건 (detail_url_template 설정 필요)")

    if items:
        print("공지 목록을 성공적으로 불러왔습니다.")

    return items

def get_content(notice: Notice, content_key: str) -> Notice:
    html = fetch_html(notice.url)
    frag = BeautifulSoup(html, "lxml")

    body = frag.select_one(content_key)
    if not body:
        notice.content = ""
        notice.images = []
        return notice

    imgs: list[bytes] = []

    for t in body.select("script, noscript"):
        t.decompose()

    for t in body.select("b, strong, u"):
        t.replace_with(f"**{t.get_text(' ', strip=True)}**")

    for t in body.select("h1, h2, h3, h4, h5, h6"):
        txt = t.get_text(" ", strip=True)
        t.replace_with(f"\n# {txt}\n")

    for t in body.select("img"):
        src = t.get("data-path") or t.get("data-src") or t.get("src")
        if not src:
            continue

        img = get_image(src, notice.url)  # src 그대로 전달
        if img:
            imgs.append(img)

    for t in body.select("table"):
        t.decompose()

    notice.content = body.get_text(" \n", strip=True)
    notice.images = imgs
    return notice


# data:[<mime>][;charset=<...>][;base64],<data>
DATA_URL_RE = re.compile(
    r"^data:(?P<mime>[^;,]+)?(?P<params>(?:;[^;,=]+(?:=[^;,]+)?)*)?(?P<base64>;base64)?,(?P<data>.*)$",
    re.IGNORECASE | re.DOTALL,
)


def _sniff_image_ext(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    # SVG는 텍스트라 시그니처가 애매하지만 흔한 패턴 정도만
    if data.lstrip().startswith(b"<svg") or b"<svg" in data[:200]:
        return "svg"
    return None


def get_image(src: str, notice_url: str, *, max_bytes: int = 8 * 1024 * 1024):
    """
    - data URL이면 (base64/plain) 파싱 + 디코딩 + 이미지 검증
    - 일반 URL이면 다운로드 + 이미지 검증
    """
    try:
        if not isinstance(src, str):
            print(f"[img] src 타입이 str이 아닙니다: {type(src)}")
            return None

        s = src.strip()
        if not s:
            return None

        # 1) data URL 처리
        if s.lower().startswith("data:"):
            m = DATA_URL_RE.match(s)
            if not m:
                print(f"[img] data URL 파싱 실패: {s[:60]}...")
                return None

            mime = (m.group("mime") or "").lower()
            is_b64 = m.group("base64") is not None
            payload = m.group("data") or ""

            # payload에 공백/개행 섞이면 제거
            if is_b64:
                b64_part = "".join(payload.split())

                # 패딩 보정
                missing = (-len(b64_part)) % 4
                if missing:
                    b64_part += "=" * missing

                try:
                    raw = base64.b64decode(b64_part, validate=True)
                except binascii.Error as exc:
                    # validate=True는 base64 문법이 조금만 깨져도 바로 잡아냅니다
                    print(f"[img] base64 디코딩 실패: {exc} / mime={mime} / head={b64_part[:30]}")
                    return None
            else:
                # base64가 아닌 data: URL (URL-encoded/plain)
                # 예: data:image/svg+xml,<svg ...> 또는 data:text/plain,hello
                raw = unquote_to_bytes(payload)

            if len(raw) > max_bytes:
                print(f"[img] data URL 너무 큼: {len(raw)} bytes (limit {max_bytes}) / mime={mime}")
                return None

            ext = _sniff_image_ext(raw)
            if not ext:
                # mime 힌트가 있으면 같이 출력
                print(f"[img] data URL 디코딩은 됐지만 이미지 시그니처 아님 / mime={mime} / head={raw[:20]}")
                return None

            return raw

        # 2) 일반 URL 처리 (상대경로 포함)
        img_url = urljoin(notice_url, s)

        image_headers = dict(settings.request_headers)
        image_headers["Referer"] = notice_url

        response = request_get(img_url, image_headers)

        raw = response.content
        if len(raw) > max_bytes:
            print(f"[img] 다운로드 이미지 너무 큼: {len(raw)} bytes (limit {max_bytes}) / url={img_url}")
            return None

        ext = _sniff_image_ext(raw)
        if not ext:
            ct = response.headers.get("Content-Type", "")
            print(f"[img] 다운로드 성공했지만 이미지 아님 / Content-Type={ct} / url={img_url} / head={raw[:20]}")
            return None

        return raw

    except Exception as exc:
        print(f"[img] 크롤링 중 오류: {exc} ({src})")
        return None