from pathlib import Path      # 운영체제에 맞는 '경로' 처리를 객체로 깔끔하게
from dotenv import load_dotenv # .env 파일을 읽어서 환경변수로 올려주는 함수
import os                     # 환경변수(os.getenv 등) 접근

BASE_DIR = Path(__file__).resolve().parent
# __file__ : "이 코드가 들어있는 파일"의 경로.
# Path(__file__).resolve() : 심볼릭 경로, 상대경로 등을 정리해서 절대경로로 만듬.
# .parent : 그 경로의 상위 폴더를 뜻함.

PROJECT_DIR = BASE_DIR.parent  # 프로젝트 루트

# local.env 위치를 app/ 또는 프로젝트 루트에서 둘 다 탐색
for cand in (BASE_DIR / "local.env", PROJECT_DIR / "local.env"):  # 후보 2곳
    if cand.exists():  # 존재하면
        load_dotenv(cand)  # 로드
        break  # 종료

TEMPLATES_DIR = BASE_DIR / "templates"  # 템플릿 폴더 절대경로

MAX_BYTES = 20 * 1024 * 1024  # 업로드 최대 용량(20MB)
MAX_CHARS = 60_000  # LLM 입력 최대 글자 수(너무 긴 문서 방지)

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-nano")  # 사용할 모델
