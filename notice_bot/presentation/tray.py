"""시스템 트레이 아이콘 (윈도우 전용, 없어도 봇은 그대로 돈다).

봇이 콘솔 창 없이 백그라운드로 도는 윈도우 데스크톱에서는 트레이 아이콘이
유일한 조작 창구다. 라즈베리파이처럼 화면이 없는 환경에서는 자동으로 꺼지고,
종료는 systemd가 보내는 SIGTERM(=stop)이 담당한다.

끄고 싶으면 환경변수 NOTICE_BOT_TRAY=0.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from typing import Callable

TOOLTIP = "충남대 공지봇"

# 프로젝트 루트 = notice_bot/presentation/tray.py 에서 두 단계 위
_ROOT = Path(__file__).resolve().parent.parent.parent
_LOG_PATH = _ROOT / "logs" / "bot.log"


def _tray_enabled() -> bool:
    raw = os.getenv("NOTICE_BOT_TRAY", "").strip().lower()
    if raw:
        return raw in ("1", "true", "y", "yes", "on")
    # 기본값: 윈도우에서만 켠다. (헤드리스 리눅스에선 어차피 못 띄운다)
    return sys.platform == "win32"


def _make_image():
    """알림 벨 모양 아이콘. (폰트에 의존하지 않으려고 도형으로 그린다)"""
    from PIL import Image, ImageDraw

    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    brand = (29, 78, 216, 255)  # #1D4ED8
    draw.ellipse((2, 2, size - 2, size - 2), fill=brand)

    white = (255, 255, 255, 255)
    draw.polygon(  # 벨 몸통
        [(20, 40), (23, 26), (32, 20), (41, 26), (44, 40)],
        fill=white,
    )
    draw.rectangle((17, 40, 47, 44), fill=white)
    draw.ellipse((28, 45, 36, 52), fill=white)  # 추

    return image


def _open(path: Path) -> None:
    """OS 기본 프로그램으로 연다. (os.startfile은 윈도우에만 있다)"""
    if not path.exists():
        return
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            import subprocess

            subprocess.Popen(["xdg-open", str(path)])
    except Exception as exc:
        print(f"[tray] 열기 실패: {exc}")


def _open_log(_icon=None, _item=None) -> None:
    _open(_LOG_PATH)


def _open_logs_folder(_icon=None, _item=None) -> None:
    _open(_LOG_PATH.parent)


def start_tray(on_quit: Callable[[], None]):
    """트레이 아이콘을 데몬 스레드에서 띄운다. 실패하면 None을 돌려준다.

    on_quit: 메뉴에서 '종료'를 눌렀을 때 호출된다. 다른 스레드에서 불리므로
             메인 이벤트 루프로 안전하게 넘기는 것은 호출자 책임이다.
    """
    if not _tray_enabled():
        print("[tray] 트레이를 쓰지 않는 환경입니다. 아이콘 없이 실행합니다.")
        return None

    try:
        import pystray
    except Exception as exc:
        # 헤드리스 리눅스에서는 import 단계에서 X 디스플레이 오류가 나기도 한다.
        # ImportError만 잡으면 봇이 통째로 죽으므로 전부 잡는다.
        print(f"[tray] 트레이를 쓸 수 없어 아이콘 없이 실행합니다: {exc}")
        return None

    def _quit(icon, _item):
        icon.visible = False
        on_quit()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("로그 보기", _open_log, default=True),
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
