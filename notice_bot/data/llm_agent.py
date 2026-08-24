from __future__ import annotations

import json as json_lib
import re

import anthropic
from bs4 import BeautifulSoup

from config import settings


class LLMError(Exception):
    pass


_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    """API 클라이언트 하나를 만들어 계속 재사용한다. (커넥션 재활용)"""
    global _client
    if _client is None:
        if not settings.llm_api_key:
            raise LLMError(
                "ANTHROPIC_API_KEY가 비어 있습니다. .env에 키를 넣어주세요."
            )
        _client = anthropic.Anthropic(
            api_key=settings.llm_api_key,
            timeout=float(settings.llm_timeout),
        )
    return _client


def _text_of(response) -> str:
    """응답에서 텍스트 블록만 이어붙인다."""
    return "".join(
        block.text for block in response.content if block.type == "text"
    ).strip()


SYSTEM_PROMPT = "너는 대학교 공지사항을 한 문장으로 요약해주는 비서야."


def _build_prompt(title: str, content: str) -> str:
    return (
        "다음은 대학교 공지사항 본문이야. 가장 핵심이 되는 내용을 한국어 "
        "**한 문장**으로만 요약해줘. 누가 무엇을 언제까지 해야 하는지가 드러나게 쓰고, "
        "마감 기한이 있으면 꼭 포함해줘. 인사말이나 세부 절차, 첨부파일 설명은 빼도 돼. "
        "문장을 여러 개 쓰지 말고, 요약 결과만 출력해.\n\n"
        f"[제목]\n{title}\n\n[본문]\n{content}"
    )


# 본문이 지나치게 길면 컨텍스트를 넘겨 지시문이 잘려나가므로 미리 자른다.
_SUMMARY_INPUT_LIMIT = 6000


def summarize(title: str, content: str) -> str:
    print(f"[LLM] 요약 요청 준비 중... (제목: {title[:40]})")

    if len(content) > _SUMMARY_INPUT_LIMIT:
        print(f"[LLM] 본문이 길어 {_SUMMARY_INPUT_LIMIT}자로 잘라서 보냅니다 (원본 {len(content)}자)")
        content = content[:_SUMMARY_INPUT_LIMIT]

    print(f"[LLM] 요약 요청 전송 중... (model={settings.llm_model})")
    try:
        response = _get_client().messages.create(
            model=settings.llm_model,
            max_tokens=512,  # 한 문장 요약이라 이 이상 필요 없다.
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _build_prompt(title, content)}],
        )
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"요약 API 요청 실패: {exc}") from exc

    print("[LLM] 응답 수신, 파싱 중...")
    summary = _text_of(response)
    if not summary:
        raise LLMError("요약 API 응답이 비어있습니다.")

    usage = getattr(response, "usage", None)
    if usage is not None:
        print(
            f"[LLM] 토큰 사용량 입력 {usage.input_tokens} / 출력 {usage.output_tokens}"
        )

    print(f"[LLM] 요약 완료 ({len(summary)}자)")
    return summary


SELECTOR_SYSTEM_PROMPT = (
    "너는 주어진 CSS 셀렉터 후보 중에서 알맞은 것을 골라주는 도우미야. "
    "후보에 없는 셀렉터를 새로 지어내지 말고, 반드시 목록에 있는 문자열을 그대로 골라. "
    "설명 없이 JSON 객체 하나만 출력해."
)


# 로그인 전용 페이지와 실제 게시판 페이지를 가르는 본문 길이 기준.
# 실측: cnujob 로그인 페이지 632자 / 정상 상세·목록 페이지 1,679~6,308자
_LOGIN_TEXT_LEN_LIMIT = 1200


def _login_page_stats(html: str) -> dict:
    """로그인 페이지 판정에 쓰인 근거를 함께 돌려준다(에러 메세지 진단용)."""
    soup = BeautifulSoup(html, "lxml")

    pw_count = len(soup.select("input[type='password']"))
    row_count = len(soup.select("tbody tr a"))

    for tag in soup.select("script, style, noscript"):
        tag.decompose()
    body = soup.select_one("body")
    text_len = len(body.get_text(" ", strip=True)) if body else 0

    # 공개 게시판이면서 상단에 로그인 위젯만 달려 있는 사이트도 흔하므로,
    # 비밀번호 입력칸이 있다는 이유만으로 막으면 안 된다. 목록 행도 없고
    # 본문 텍스트도 거의 없을 때만 로그인 전용 페이지로 판단한다.
    is_login = pw_count > 0 and row_count == 0 and text_len < _LOGIN_TEXT_LEN_LIMIT

    return {
        "is_login": is_login,
        "pw": pw_count,
        "rows": row_count,
        "text_len": text_len,
    }


def _looks_like_login_page(html: str) -> bool:
    return _login_page_stats(html)["is_login"]


# 2026-08-11, 2026.08.11, 2026년 8월 11일, 26.08.11 등 2자리 연도까지 인식
DATE_RE = re.compile(r"\b(\d{2}|\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})")

# 본문 컨테이너 후보에서 제외할 영역
_NON_BODY_SELECTOR = "nav, header, footer, script, style, noscript, form"


def _css_of(el) -> list[str]:
    """요소 하나에 대해 시도해볼 만한 CSS 셀렉터 후보들."""
    out: list[str] = []
    el_id = el.get("id")
    if el_id:
        out.append(f"#{el_id}")

    classes = [c for c in (el.get("class") or []) if c and not c.isdigit()]
    if classes:
        out.append(el.name + "".join(f".{c}" for c in classes))
        for c in classes:
            out.append(f".{c}")
            out.append(f"{el.name}.{c}")

    # class/id가 없는 표 셀은 위치로 지정
    if el.name == "td":
        siblings = [s for s in el.parent.find_all("td", recursive=False)]
        if el in siblings:
            out.append(f"td:nth-of-type({siblings.index(el) + 1})")

    return out


def collect_date_candidates(list_html: str, max_rows: int = 5) -> list[str]:
    """목록의 각 행에서 '날짜'를 집어내는 셀렉터 후보를 실제로 검증해서 만든다.

    후보를 만든 뒤 모든 행에 대해 직접 적용해보고, 전부 날짜 형태로 뽑히는
    셀렉터만 남기므로 LLM이 없어도 정답에 가깝다.
    """
    soup = BeautifulSoup(list_html, "lxml")
    tbody = soup.select_one("tbody")
    if not tbody:
        return []

    rows = tbody.select("tr")[:max_rows]
    if not rows:
        return []

    candidates: list[str] = []
    for row in rows:
        for el in row.find_all(True):
            txt = el.get_text(" ", strip=True)
            if not txt or not DATE_RE.search(txt):
                continue
            # 날짜를 품은 가장 안쪽 요소만 후보로 삼는다
            if any(DATE_RE.search(ch.get_text(" ", strip=True)) for ch in el.find_all(True)):
                continue
            for sel in _css_of(el):
                if sel not in candidates:
                    candidates.append(sel)

    # 실제로 모든 행에서 날짜가 뽑히는지 검증
    verified: list[tuple[int, int, str]] = []
    for sel in candidates:
        hits = 0
        for row in rows:
            try:
                found = row.select_one(sel)
            except Exception:
                hits = -1
                break
            if found and DATE_RE.search(found.get_text(" ", strip=True)):
                hits += 1
        if hits == len(rows):
            # class 기반 셀렉터를 nth-of-type보다 선호
            priority = 1 if sel.startswith("td:nth-of-type") else 0
            verified.append((priority, len(sel), sel))

    verified.sort()
    return [sel for _, _, sel in verified]


def _content_score(el) -> tuple[int, int, int]:
    """(링크를 뺀 본문 글자수, 이미지 수, iframe 수).

    메뉴/목차처럼 링크 텍스트만 잔뜩 있는 껍데기를 걸러내기 위해 링크 글자수는 뺀다.
    본문이 이미지나 PDF 뷰어(iframe)뿐인 공지도 있으므로 그것들도 함께 센다.
    """
    text_len = len(el.get_text(" ", strip=True))
    link_len = sum(len(a.get_text(" ", strip=True)) for a in el.find_all("a"))
    own_len = max(text_len - link_len, 0)
    return own_len, len(el.find_all("img")), len(el.find_all("iframe"))


def collect_body_candidates(detail_html: str, top_n: int = 8) -> list[tuple[str, int, str]]:
    """상세 페이지에서 본문 컨테이너 후보를 (셀렉터, 글자수, 미리보기)로 만든다."""
    soup = BeautifulSoup(detail_html, "lxml")
    for tag in soup.select(_NON_BODY_SELECTOR):
        tag.decompose()

    kept: list[tuple] = []  # (el, own_len, imgs, frames)
    for el in soup.find_all(["div", "article", "section", "td"]):
        own_len, imgs, frames = _content_score(el)
        if own_len < 50 and imgs == 0 and frames == 0:
            continue
        kept.append((el, own_len, imgs, frames))

    # 안쪽 후보가 본문 대부분을 이미 담고 있으면 바깥 껍데기(#wrap 등)는 버린다
    inner_only = []
    for el, own_len, imgs, frames in kept:
        covered = any(
            other is not el
            and other in el.descendants
            and (other_own >= own_len * 0.7 or (own_len == 0 and other_own > 0))
            for other, other_own, _, _ in kept
        )
        if not covered:
            inner_only.append((el, own_len, imgs, frames))

    scored: list[tuple[int, int, str, str]] = []
    seen: set[str] = set()
    for el, own_len, imgs, frames in inner_only:
        for sel in _css_of(el):
            if sel in seen:
                continue
            try:
                if len(soup.select(sel)) != 1:
                    continue
            except Exception:
                continue
            seen.add(sel)
            preview = el.get_text(" ", strip=True)[:80]
            if not preview:
                preview = f"(텍스트 없음, 이미지 {imgs}개 / iframe {frames}개)"
            scored.append((own_len, imgs + frames, sel, preview))
            break

    scored.sort(reverse=True)
    return [(sel, own_len, preview) for own_len, _, sel, preview in scored[:top_n]]


def _build_selector_prompt(
    date_candidates: list[str], body_candidates: list[tuple[str, int, str]]
) -> str:
    date_lines = "\n".join(f"- {c}" for c in date_candidates) or "- (없음)"
    body_lines = (
        "\n".join(
            f"- {sel}  (글자수 {length}, 내용: {preview}...)"
            for sel, length, preview in body_candidates
        )
        or "- (없음)"
    )

    return (
        "대학교 게시판에서 뽑아낸 CSS 셀렉터 후보 목록이야. "
        "각 목록에서 가장 알맞은 것을 하나씩 골라줘.\n\n"
        "[1] list_date_key 후보 — 목록에서 게시글의 '등록일'이 들어있는 요소:\n"
        f"{date_lines}\n\n"
        "[2] content_body_key 후보 — 상세 페이지에서 '게시글 본문'이 들어있는 요소.\n"
        "제목/작성자/조회수/첨부파일 목록이 아니라 실제 안내문 내용이 담긴 것을 골라.\n"
        f"{body_lines}\n\n"
        "반드시 위 후보에 있는 문자열을 그대로 골라서 아래 형식의 JSON 하나만 출력해.\n"
        "{\"list_date_key\": \"...\", \"content_body_key\": \"...\"}"
    )


def infer_site_selectors(list_html: str, detail_html: str) -> dict[str, str]:
    print("[LLM] 로그인 페이지 여부 확인 중...")
    list_stats = _login_page_stats(list_html)
    detail_stats = _login_page_stats(detail_html)
    print(f"[LLM] 목록 페이지 판정: {list_stats}")
    print(f"[LLM] 상세 페이지 판정: {detail_stats}")

    culprits = [
        name
        for name, st in (("목록", list_stats), ("상세", detail_stats))
        if st["is_login"]
    ]
    if culprits:
        st = list_stats if culprits[0] == "목록" else detail_stats
        raise LLMError(
            f"{'/'.join(culprits)} 페이지가 로그인 전용 페이지로 보입니다 "
            f"(비밀번호칸 {st['pw']}개 / 목록행 {st['rows']}개 / 본문 {st['text_len']}자). "
            "이 봇은 로그인이 필요한 사이트는 크롤링할 수 없으니, "
            "로그인 없이 바로 열리는 공지 게시판 URL을 입력해주세요."
        )

    print("[LLM] 후보 셀렉터 추출 중...")
    date_candidates = collect_date_candidates(list_html)
    body_candidates = collect_body_candidates(detail_html)
    print(f"[LLM] 날짜 후보 {len(date_candidates)}개: {date_candidates[:5]}")
    print(f"[LLM] 본문 후보 {len(body_candidates)}개: {[c[0] for c in body_candidates]}")

    if not date_candidates:
        raise LLMError(
            "목록에서 날짜가 들어있는 칸을 찾지 못했습니다. "
            "게시글 목록이 있는 페이지(표 형태)의 주소가 맞는지 확인해주세요."
        )
    if not body_candidates:
        raise LLMError(
            "상세 페이지에서 본문으로 볼 만한 영역을 찾지 못했습니다. "
            "게시글 하나를 연 페이지의 주소가 맞는지 확인해주세요."
        )

    # 코드로 뽑아낸 1순위 후보. LLM이 실패해도 이 값으로 진행한다.
    fallback = {
        "list_date_key": date_candidates[0],
        "content_body_key": body_candidates[0][0],
    }

    prompt = _build_selector_prompt(date_candidates, body_candidates)
    print(f"[LLM] 프롬프트 길이 {len(prompt)}자 (예전엔 HTML 통째로 3만자+였음)")

    print(f"[LLM] 셀렉터 선택 요청 전송 중... (model={settings.llm_model})")
    try:
        response = _get_client().messages.create(
            model=settings.llm_model,
            max_tokens=512,
            system=SELECTOR_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            # 키 이름을 스키마로 강제해 엉뚱한 JSON이 나오는 것을 막는다.
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "list_date_key": {"type": "string"},
                            "content_body_key": {"type": "string"},
                        },
                        "required": ["list_date_key", "content_body_key"],
                        "additionalProperties": False,
                    },
                }
            },
        )
    except Exception as exc:
        print(f"[LLM] 요청 실패 → 코드가 뽑은 후보로 대체합니다: {exc}")
        return fallback

    print("[LLM] 응답 파싱 중...")
    raw = _text_of(response)
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()

    try:
        parsed = json_lib.loads(raw)
    except Exception as exc:
        print(f"[LLM] JSON 파싱 실패 → 코드가 뽑은 후보로 대체합니다: {exc} / raw={raw[:120]}")
        return fallback

    list_date_key = str(parsed.get("list_date_key") or "").strip()
    content_body_key = str(parsed.get("content_body_key") or "").strip()

    # LLM이 후보에 없는 값을 지어내면 코드가 뽑은 값으로 되돌린다.
    if list_date_key not in date_candidates:
        print(f"[LLM] 날짜 셀렉터 '{list_date_key}'는 후보에 없음 → {fallback['list_date_key']} 사용")
        list_date_key = fallback["list_date_key"]
    if content_body_key not in [c[0] for c in body_candidates]:
        print(f"[LLM] 본문 셀렉터 '{content_body_key}'는 후보에 없음 → {fallback['content_body_key']} 사용")
        content_body_key = fallback["content_body_key"]

    print(f"[LLM] 셀렉터 확정: list_date_key={list_date_key}, content_body_key={content_body_key}")
    return {"list_date_key": list_date_key, "content_body_key": content_body_key}
