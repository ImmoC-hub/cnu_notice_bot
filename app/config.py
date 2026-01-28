from pathlib import Path  # path utilities
from dotenv import load_dotenv  # load .env config
import os  # env access

BASE_DIR = Path(__file__).resolve().parent  # current dir
PROJECT_DIR = BASE_DIR.parent  # project root

TEMPLATES_DIR = BASE_DIR / "web" / "templates"  # templates dir

MAX_CHARS = 2000  # LLM input cap
