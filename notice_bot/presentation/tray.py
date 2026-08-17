"""시스템 트레이 아이콘.

봇은 콘솔 창 없이 백그라운드로 돌기 때문에, 트레이 아이콘이 유일한 조작 창구다.
- 웹 열기 / 로그 열기
- 종료 (메인 루프에 종료 신호를 보낸다)

pystray가 없거나 트레이를 못 만드는 환경이면 조용히 비활성화되고 봇은 그대로 돈다.
"""

from __future__ import annotations

import os
import threading
import webbrowser
from pathlib import Path
from typing import Callable

from config import settings

TOOLTIP = "충남대 공지봇"

# 프로젝트 루트 = notice_bot/presentation/tray.py 에서 두 단계 위
_ROOT = Path(__file__).resolve().parent.parent.parent
_LOG_PATH = _ROOT / "logs" / "bot.log"


def _make_image():
    """알림 벨 모양 아이콘. (폰트에 의존하지 않으려고 도형으로 그린다)"""
    from PIL import Image, ImageDraw

    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    brand = (29, 78, 216, 255)  # ui.py의 BRAND_COLOR와 동일한 #1D4ED8
    draw.ellipse((2, 2, size - 2, size - 2), fill=brand)

    white = (255, 255, 255, 255)
    draw.polygon(  # 벨 몸통
        [(20, 40), (23, 26), (32, 20), (41, 26), (44, 40)],
        fill=white,
    )
    draw.rectangle((17, 40, 47, 44), fill=white)
    draw.ellipse((28, 45, 36, 52), fill=white)  # 추

    return image


def _open_web(_icon=None, _item=None) -> None:
    webbrowser.open(settings.web_url)


def _open_log(_icon=None, _item=None) -> None:
    if _LOG_PATH.exists():
        os.startfile(_LOG_PATH)


def _open_logs_folder(_icon=None, _item=None) -> None:
    folder = _LOG_PATH.parent
    if folder.exists():
        os.startfile(folder)


def start_tray(on_quit: Callable[[], None]):
    """트레이 아이콘을 데몬 스레드에서 띄운다. 실패하면 None을 돌려준다.

    on_quit: 메뉴에서 '종료'를 눌렀을 때 호출된다. 다른 스레드에서 불리므로
             메인 이벤트 루프로 안전하게 넘기는 것은 호출자 책임이다.
    """
    try:
        import pystray
    except ImportError:
        print("[tray] pystray가 없어 트레이 아이콘 없이 실행합니다.")
        return None

    def _quit(icon, _item):
        icon.visible = False
        on_quit()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(
            "웹 페이지 열기",
            _open_web,
            default=True,  # 아이콘 클릭 시 기본 동작
        ),
        pystray.MenuItem("로그 보기", _open_log),
        pystray.MenuItem("로그 폴더 열기", _open_logs_folder),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("종료", _quit),
    )

    try:
        icon = pystray.Icon("cnu_notice_bot", _make_image(), TOOLTIP, menu)
    except Exception as exc:  # 아이콘 생성 실패가 봇을 죽이면 안 된다
        print(f"[tray] 트레이 아이콘 생성 실패: {exc}")
        return None

    thread = threading.Thread(target=icon.run, name="tray", daemon=True)
    thread.start()
    return icon
