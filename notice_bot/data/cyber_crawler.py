"""충남대 사이버캠퍼스(DCS 통합 LMS) 크롤러.

기존 crawler.py는 공개 게시판 HTML을 파싱하지만, 사이버캠퍼스는
로그인이 필요한 데다 화면이 JSON API로만 그려지므로 방식이 완전히 다르다.

- 로그인   : https://dcs-lcms.cnu.ac.kr  (LCMS, 계정/세션 담당)
- 강의실   : https://dcs-learning.cnu.ac.kr  (LMS, 공지 API가 여기 있음)

두 서버 모두 API 호출 규약이 같다.
  POST {base}/api/v1/{path}
  body: e=<AES-256-CBC(IV=0) + base64로 감싼 JSON>
  응답: {"header": {"code": 200, "msg": "OK"}, "body": {...}}  (응답은 평문 JSON)

AES 키는 브라우저 JS(gibberish-aes.js)에 평문 상수로 박혀 있는 값이라
비밀이 아니라 '규약'에 가깝다. 비밀번호만 RSA로 따로 암호화해 보낸다.
"""

from __future__ import annotations

import base64
import json
import re
import threading

import requests
from bs4 import BeautifulSoup
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import load_der_public_key

from config import settings

LCMS_URL = "https://dcs-lcms.cnu.ac.kr"
LMS_URL = "https://dcs-learning.cnu.ac.kr"

# 브라우저 JS에 공개된 API 페이로드 암호화 키 (비밀키가 아니라 전송 규약)
_SEC_KEY = b"dJoviA4NUgrSM73R5uIrNaJtPCd1zA78"
_IV = b"\x00" * 16


# 세션이 만료됐을 때 API가 header.code로 돌려주는 값. (본문은 평문 JSON이다)
_AUTH_ERROR_CODES = (401, 403, "401", "403")


class CyberError(Exception):
    """사이버캠퍼스 로그인/크롤링 실패."""


# ======================= 전송 계층 =======================


def _aes_encode(plain: str) -> str:
    data = plain.encode("utf-8")
    pad = 16 - len(data) % 16
    data += bytes([pad]) * pad
    encryptor = Cipher(algorithms.AES(_SEC_KEY), modes.CBC(_IV)).encryptor()
    return base64.b64encode(encryptor.update(data) + encryptor.finalize()).decode()


def _aes_decode(b64_text: str) -> str:
    raw = base64.b64decode(b64_text)
    decryptor = Cipher(algorithms.AES(_SEC_KEY), modes.CBC(_IV)).decryptor()
    out = decryptor.update(raw) + decryptor.finalize()
    return out[: -out[-1]].decode("utf-8")


def _rsa_encrypt(public_key_b64: str, plain: str) -> str:
    """로그인 페이지가 내려준 공개키로 비밀번호를 암호화한다. (브라우저의 JSEncrypt와 동일)"""
    key = load_der_public_key(base64.b64decode(public_key_b64))
    return base64.b64encode(
        key.encrypt(plain.encode("utf-8"), padding.PKCS1v15())
    ).decode()


def _strip_html(html: str) -> str:
    """공지 본문 HTML을 디스코드에 보낼 만한 평문으로 바꾼다."""
    if not html:
        return ""

    frag = BeautifulSoup(html, "lxml")

    for tag in frag.select("script, noscript, style"):
        tag.decompose()
    for tag in frag.select("b, strong, u"):
        tag.replace_with(f"**{tag.get_text(' ', strip=True)}**")
    for tag in frag.select("h1, h2, h3, h4, h5, h6"):
        tag.replace_with(f"\n# {tag.get_text(' ', strip=True)}\n")
    for tag in frag.select("br"):
        tag.replace_with("\n")
    for tag in frag.select("table"):
        tag.decompose()

    text = frag.get_text(" \n", strip=True)
    return re.sub(r"\n{3,}", "\n\n", text)


# ======================= 클라이언트 =======================


class CyberClient:
    """사이버캠퍼스 세션 하나를 들고 공지를 읽어오는 클라이언트.

    세션이 만료되면 API가 로그인 페이지를 돌려주므로, 그 경우 한 번만
    다시 로그인하고 같은 요청을 재시도한다.
    """

    def __init__(
        self,
        user_id: str,
        password: str,
        *,
        use_cnu_auth: bool = True,
        timeout: int = 30,
    ):
        if not user_id or not password:
            raise CyberError(
                "사이버캠퍼스 계정이 설정되지 않았습니다. "
                ".env의 CYBER_USER_ID / CYBER_PASSWORD를 확인해주세요."
            )

        self.user_id = user_id
        self.password = password
        self.use_cnu_auth = use_cnu_auth
        self.timeout = timeout

        self.session = requests.Session()
        self.session.headers.update(settings.request_headers)
        self.logged_in = False
        self._lock = threading.Lock()

    # ---------- 로그인 ----------

    def login(self) -> None:
        """LCMS에 로그인하고, 이어서 LMS 세션까지 열어둔다."""
        page = self.session.get(f"{LCMS_URL}/login", timeout=self.timeout)
        page.raise_for_status()
        page.encoding = "utf-8"

        frag = BeautifulSoup(page.text, "lxml")
        key_input = frag.select_one("form[name='loginForm'] input[name='key']")
        ip_input = frag.select_one("form[name='loginForm'] input[name='user_ip']")

        if not key_input or not key_input.get("value"):
            raise CyberError("로그인 페이지에서 공개키를 찾지 못했습니다. (사이트 구조 변경 의심)")

        public_key = key_input["value"]
        user_ip = ip_input.get("value", "") if ip_input else ""

        payload = {
            "redirect_url": "",
            "key": public_key,
            "univ_no": "CNU",
            "org_password": "",
            "user_ip": user_ip,
            "user_id": self.user_id,
        }

        if self.use_cnu_auth:
            # 충남대 통합인증(포털 계정) — 비밀번호를 그대로 보낸다.
            path = "/user/apiCnuAuthLogin"
            payload["user_password"] = self.password
            payload["cnu_auth"] = "Y"
        else:
            # 사이버캠퍼스 자체 계정 — 공개키로 암호화해서 보낸다.
            path = "/user/login"
            payload["user_password"] = _rsa_encrypt(public_key, self.password)

        try:
            body = self._request(LCMS_URL, path, payload, allow_relogin=False)
        except CyberError as exc:
            mode = "충남대 통합인증(포털 비밀번호)" if self.use_cnu_auth else "사이버캠퍼스 자체 계정"
            raise CyberError(
                f"로그인 실패 — 현재 {mode} 방식으로 시도했습니다.\n{exc}\n"
                "비밀번호가 맞다면 .env의 CYBER_USE_CNU_AUTH 값을 반대로 바꿔보세요."
            ) from exc

        ret_code = str(body.get("ret_code", ""))
        if ret_code == "0":
            raise CyberError("개인정보 이용 동의가 필요합니다. 사이버캠퍼스에 직접 로그인해 동의해주세요.")
        if ret_code == "-1":
            raise CyberError("미승인 사용자입니다. 사이버캠퍼스 관리자에게 문의해주세요.")
        if ret_code == "-2":
            raise CyberError("초기 비밀번호 상태입니다. 사이버캠퍼스에서 비밀번호를 먼저 변경해주세요.")

        # 로그인 성공 시 브라우저는 redirect_url로 이동한다.
        # 그 이동으로 LMS(dcs-learning) 세션이 열리므로 여기서도 따라간다.
        redirect_url = body.get("redirect_url") or LMS_URL
        if not redirect_url.startswith(LMS_URL):
            redirect_url = LMS_URL
        self.session.get(redirect_url, timeout=self.timeout, allow_redirects=True)

        self.logged_in = True
        print("[사이버캠퍼스] 로그인 성공")

    def ensure_login(self) -> None:
        if not self.logged_in:
            self.login()

    # ---------- API 호출 ----------

    def _request(
        self,
        base: str,
        path: str,
        payload: dict,
        *,
        allow_relogin: bool = True,
    ) -> dict:
        url = f"{base}/api/v1{path}"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{base}/",
            "Origin": base,
        }
        data = {"e": _aes_encode(json.dumps(payload, ensure_ascii=False))}

        response = self.session.post(
            url, data=data, headers=headers, timeout=self.timeout
        )
        response.encoding = "utf-8"

        try:
            parsed = response.json()
        except ValueError:
            # 세션이 끊기면 JSON 대신 로그인 페이지(HTML)가 돌아오기도 한다.
            if allow_relogin:
                return self._relogin_and_retry(base, path, payload)
            raise CyberError(
                f"{path} 호출 응답이 JSON이 아닙니다. (status={response.status_code}) "
                "계정 정보나 로그인 방식(CYBER_USE_CNU_AUTH)을 확인해주세요."
            )

        header = parsed.get("header") or {}
        code = header.get("code")

        # 봇은 계속 떠 있으면서 세션 하나를 오래 쓰기 때문에, 다음 확인 때
        # 서버 쪽 세션이 이미 만료돼 있는 경우가 흔하다. 그때는 JSON 안에
        # 401(인증 만료)이 담겨 오므로, 다시 로그인하고 같은 요청을 한 번 더 보낸다.
        if code in _AUTH_ERROR_CODES and allow_relogin:
            return self._relogin_and_retry(base, path, payload)

        if code != 200:
            raise CyberError(f"{path} 호출 실패 (code={code}, msg={header.get('msg')})")

        return parsed.get("body") or {}

    def _relogin_and_retry(self, base: str, path: str, payload: dict) -> dict:
        """세션이 만료됐을 때 새로 로그인하고 같은 요청을 한 번만 다시 보낸다."""
        print("[사이버캠퍼스] 세션이 만료되어 다시 로그인합니다...")
        self.logged_in = False
        # 만료된 쿠키를 그대로 들고 가면 새 로그인까지 거부당할 수 있어 비운다.
        self.session.cookies.clear()
        self.login()
        return self._request(base, path, payload, allow_relogin=False)

    def api(self, path: str, payload: dict, *, base: str = LMS_URL) -> dict:
        with self._lock:
            self.ensure_login()
            return self._request(base, path, payload)

    # ---------- 사용자 / 수강 과목 ----------

    def get_user_info(self) -> dict:
        return self.api("/user/getUserInfo", {})

    def get_current_term(self) -> tuple[str, str]:
        """LMS가 알려주는 '현재 학기'. (예: ("2026", "20") = 2026학년도 2학기)"""
        info = self.get_user_info()
        return str(info.get("cur_term_year") or ""), str(info.get("cur_term_cd") or "")

    def get_my_courses(self, term_year: str, term_cd: str) -> list[dict]:
        """해당 학기에 내가 수강 중인 과목 목록."""
        body = self.api(
            "/course/getStdMyCourseList",
            {"term_year": str(term_year), "term_cd": int(term_cd)},
        )
        return list(body.get("course_list") or [])

    # ---------- 공지 ----------

    def get_course_notices(self, course: dict, limit: int = 10) -> list[dict]:
        """과목 하나의 공지 목록. 상단 고정 공지도 같이 모아서 돌려준다."""
        course_data = course_param(course)

        items: list[dict] = []
        seen: set = set()

        try:
            pinned = self.api("/board/notice/list/top", course_data).get("list") or []
        except CyberError as exc:
            print(f"[사이버캠퍼스] '{course.get('course_nm')}' 고정 공지 조회 실패: {exc}")
            pinned = []

        listed = self.api(
            "/board/notice/list",
            dict(course_data, q_key="", q_where_type="", offset=0, limit=limit),
        ).get("list") or []

        for item in list(pinned) + list(listed):
            no = item.get("boarditem_no")
            if not no or no in seen:
                continue
            seen.add(no)
            # 목록 응답에 과목명이 빠지는 경우가 있어 확실히 채워둔다.
            item.setdefault("course_nm", course.get("course_nm"))
            items.append(item)

        return items

    def get_agenda_notices(self, limit: int = 10) -> list[dict]:
        """알림마당(사이버캠퍼스 전체) 공지 목록. 과목과 무관한 시스템 공지."""
        body = self.api(
            "/agenda/notice/list",
            {
                "q_key": "",
                "q_where_type": "",
                "course_id": None,
                "board_gubun": "",
                "offset": 0,
                "limit": limit,
            },
        )
        return list(body.get("list") or [])

    # ---------- 과제 ----------

    def get_course_homeworks(self, course: dict) -> list[dict]:
        """과목 하나의 과제 목록.

        과제만 따로 주는 목록 API는 없다. 강의실 화면이 그러듯 주차 학습요소와
        기타 학습요소를 받아, 그 안에서 module_type이 'LR'(과제)인 것만 골라낸다.
        나머지 타입은 LV(동영상) LS(자료) LD(토론) LT(팀프로젝트) LQ/LE(퀴즈/시험)다.
        """
        course_id = course.get("course_id")
        class_no = course.get("class_no")
        course_nm = course.get("course_nm") or ""

        homeworks: list[dict] = []
        seen: set = set()

        def add(homework: dict | None) -> None:
            if not homework or homework["report_no"] in seen:
                return
            seen.add(homework["report_no"])
            homework["course_nm"] = course_nm
            homeworks.append(homework)

        weeks = self.api(
            "/week/getStdWeekList",
            {"course_id": course_id, "class_no": class_no, "is_current": "Y"},
        ).get("week_list") or []

        for week in weeks:
            for seq in week.get("seq_list") or []:
                for item in seq.get("learning_list") or []:
                    if item.get("module_type") == MODULE_HOMEWORK:
                        add(_homework_from_week(item, week))

        etc = self.api(
            "/week/getStdEtcList",
            {"course_id": course_id, "is_current": "Y"},
        ).get("etc_list") or []

        for item in etc:
            if item.get("module_type") == MODULE_HOMEWORK:
                add(_homework_from_etc(item))

        return homeworks

    def get_notice_content(self, boarditem_no, *, is_course: bool = True) -> str:
        """공지 본문(HTML)을 평문으로 바꿔 돌려준다. 실패해도 예외 대신 빈 문자열."""
        path = "/board/notice/info" if is_course else "/agenda/notice/info"
        try:
            body = self.api(path, {"no": boarditem_no})
        except CyberError as exc:
            print(f"[사이버캠퍼스] 본문 조회 실패(no={boarditem_no}): {exc}")
            return ""

        for key in ("boarditem_content", "boarditem_contents", "content", "contents"):
            value = body.get(key)
            if value:
                return _strip_html(value)

        return ""


# ======================= 공지 항목 해석 =======================

# 과목 공지 API가 요구하는 과목 정보 (브라우저의 sessionStorage currentCourseData와 동일)
_COURSE_KEYS = (
    "course_id",
    "class_no",
    "course_nm",
    "term_year",
    "term_cd",
    "term_cd_nm",
    "subject_cd",
)


def course_param(course: dict) -> dict:
    return {key: course.get(key) for key in _COURSE_KEYS}


def notice_detail_url(boarditem_no, *, is_course: bool = True) -> str:
    """공지 상세 페이지 주소. 과목 공지는 강의실(/std) 아래에 있다."""
    prefix = "/std/noticeDetail" if is_course else "/noticeDetail"
    return f"{LMS_URL}{prefix}?no={boarditem_no}"


def is_course_notice_url(url: str) -> bool:
    return "/std/noticeDetail" in url


def boarditem_no_from_url(url: str) -> str:
    return url.rsplit("no=", 1)[-1]


def pick_title(item: dict) -> str:
    title = (item.get("boarditem_title") or "").strip()
    course = pick_course_name(item)
    return f"[{course}] {title}" if course else title


def pick_course_name(item: dict) -> str:
    for key in ("course_nm", "course_name", "subject_nm", "subject_name"):
        value = (item.get(key) or "").strip()
        if value:
            return value
    return ""


def pick_date(item: dict) -> str:
    for key in ("insert_dt", "reg_dt", "create_dt", "update_dt"):
        value = (item.get(key) or "").strip()
        if value:
            return value
    return ""


# ======================= 과제 항목 해석 =======================

# 학습요소 중 과제를 가리키는 코드. (LMS가 module_type으로 내려준다)
MODULE_HOMEWORK = "LR"


def _join_dt(day, hour=None, minute=None) -> str:
    """'2026-09-01' + '23' + '59' → '2026-09-01 23:59'. 시/분이 없으면 날짜만."""
    day = (str(day or "")).strip()
    if not day:
        return ""
    if hour is None or str(hour).strip() == "":
        return day
    return f"{day} {str(hour).strip().zfill(2)}:{str(minute or '0').strip().zfill(2)}"


def _homework_from_week(item: dict, week: dict) -> dict:
    """주차 안에 들어 있는 과제. (제목/기간이 주차 학습요소 필드에 담겨 있다)"""
    return {
        "report_no": item.get("contents_id"),
        "title": (item.get("weekseq_nm") or "").strip(),
        "content": item.get("weekseq_content") or "",
        "start": _join_dt(
            item.get("weekseq_str_dt"),
            item.get("weekseq_str_dt_hour"),
            item.get("weekseq_str_dt_min"),
        ),
        "end": _join_dt(
            item.get("weekseq_end_dt"),
            item.get("weekseq_end_dt_hour"),
            item.get("weekseq_end_dt_min"),
        ),
        "add_start": (item.get("report_add_str_dt") or "").strip(),
        "add_end": (item.get("report_add_end_dt") or "").strip(),
        "week_no": week.get("week_no"),
    }


def _homework_from_etc(item: dict) -> dict:
    """주차에 속하지 않는 '기타 학습요소' 과제. 필드 이름이 주차 쪽과 다르다."""
    return {
        "report_no": item.get("report_no"),
        "title": (item.get("report_nm") or "").strip(),
        "content": item.get("report_content") or "",
        "start": (item.get("apply_str_dt") or "").strip(),
        "end": (item.get("apply_end_dt") or "").strip(),
        "add_start": (item.get("add_str_dt") or "").strip(),
        "add_end": (item.get("add_end_dt") or "").strip(),
        "week_no": None,
    }


def homework_detail_url(report_no) -> str:
    """과제 상세 페이지 주소.

    과제 화면은 공지와 달리 주소로 특정 과제를 열 수 없고(강의실에서 넘어갈 때
    브라우저 세션에 담아 전달한다) 과제 목록 화면이 열린다. 그래도 공지마다
    주소가 달라야 DB에서 구분되므로 report_no를 붙여둔다.
    """
    return f"{LMS_URL}/std/task?report_no={report_no}"


def is_homework_url(url: str) -> bool:
    return "/std/task?" in url


def homework_title(homework: dict) -> str:
    title = homework.get("title") or "(제목 없음)"
    course = (homework.get("course_nm") or "").strip()
    week_no = homework.get("week_no")
    if week_no:
        title = f"{week_no}주차 · {title}"
    return f"[{course}] {title}" if course else title


def homework_date(homework: dict) -> str:
    """목록 정렬과 메세지 부제목에 쓰는 값. 마감일이 곧 과제의 '날짜'다."""
    end = homework.get("end") or ""
    return f"{end} 마감" if end else (homework.get("start") or "")


def homework_body(homework: dict) -> str:
    """제출 기간과 안내문을 슬랙에 그대로 띄울 본문으로 만든다."""
    lines = []

    period = " ~ ".join(x for x in (homework.get("start"), homework.get("end")) if x)
    if period:
        lines.append(f"*제출 기간* {period}")

    add_period = " ~ ".join(x for x in (homework.get("add_start"), homework.get("add_end")) if x)
    if add_period:
        lines.append(f"*추가 제출 기간* {add_period}")

    guide = _strip_html(homework.get("content") or "")
    if guide:
        lines.append("")
        lines.append(guide)

    return "\n".join(lines)


# ======================= 연결 점검용 =======================


def check() -> None:
    """`python notice_bot/cyber_check.py`로 계정/연결만 빠르게 확인한다."""
    client = CyberClient(
        settings.cyber_user_id,
        settings.cyber_password,
        use_cnu_auth=settings.cyber_use_cnu_auth,
    )
    client.login()

    info = client.get_user_info()
    print(f"로그인 계정 : {info.get('full_name')} ({info.get('user_no')}) / {info.get('dept_nm')}")

    term_year, term_cd = client.get_current_term()
    courses = client.get_my_courses(term_year, term_cd)
    print(f"현재 학기 : {term_year}학년도 {term_cd} / 수강 과목 {len(courses)}개\n")

    total = 0
    homework_total = 0
    for course in courses:
        items = client.get_course_notices(course, limit=settings.cyber_list_limit)
        total += len(items)
        print(f"[{course.get('course_nm')}] 공지 {len(items)}건")
        for item in items[:3]:
            print(f"   - {pick_date(item)} | {item.get('boarditem_title')}")

        homeworks = client.get_course_homeworks(course)
        homework_total += len(homeworks)
        print(f"[{course.get('course_nm')}] 과제 {len(homeworks)}건")
        for homework in homeworks[:3]:
            print(f"   - {homework_date(homework)} | {homework.get('title')}")

    agenda = client.get_agenda_notices(limit=3)
    print(f"\n[알림마당(전체 공지)] {len(agenda)}건")
    for item in agenda[:3]:
        print(f"   - {pick_date(item)} | {item.get('boarditem_title')}")

    print(f"\n과목 공지 총 {total}건, 과제 총 {homework_total}건.")
    if total == 0 and homework_total == 0:
        print("※ 아직 등록된 과목 공지/과제가 없습니다. (학기 시작 전이면 정상입니다)")
