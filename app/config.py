from pathlib import Path  # 경로 처리
from dotenv import load_dotenv  # .env 로드
import os  # 환경변수

BASE_DIR = Path(__file__).resolve().parent  # .../app
PROJECT_DIR = BASE_DIR.parent  # 프로젝트 루트

# local.env 위치를 app/ 또는 프로젝트 루트에서 둘 다 탐색
for cand in (BASE_DIR / "local.env", PROJECT_DIR / "local.env"):  # 후보 2곳
    if cand.exists():  # 존재하면
        load_dotenv(cand)  # 로드
        break  # 종료

TEMPLATES_DIR = BASE_DIR / "templates"  # 템플릿 폴더 절대경로

MAX_BYTES = 20 * 1024 * 1024  # 업로드 최대 용량(20MB)
MAX_CHARS = 60_000  # LLM 입력 최대 글자 수(너무 긴 문서 방지)

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")  # 사용할 모델
