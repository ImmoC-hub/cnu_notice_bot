from pathlib import Path      # 운영체제에 맞는 '경로' 처리를 객체로 깔끔하게
from dotenv import load_dotenv # .env 파일을 읽어서 환경변수로 올려주는 함수
import os                     # 환경변수(os.getenv 등) 접근


BASE_DIR = Path(__file__).resolve().parent # 앱 절대경로
PROJECT_DIR = BASE_DIR.parent  # 프로젝트 루트

TEMPLATES_DIR = BASE_DIR/"web"/"templates"  # 템플릿 폴더 절대경로

MAX_CHARS = 2000  # LLM 입력 최대 글자 수(너무 긴 글 방지)

load_dotenv(PROJECT_DIR/"local.env") # 환경변수에 OpenAI API 키 등록.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-nano")  # 사용할 모델
