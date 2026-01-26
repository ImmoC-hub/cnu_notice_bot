from io import BytesIO  # bytes -> file-like
from typing import List, Tuple  # 타입 힌트
from pypdf import PdfReader  # PDF 파서

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))  # bytes로 PDF 읽기
    texts: List[str] = []  # 페이지 텍스트 누적
    for page in reader.pages:  # 페이지 순회
        t = page.extract_text() or ""  # 텍스트 추출
        if t.strip():  # 공백만 아니면
            texts.append(t)  # 추가
    return "\n\n".join(texts).strip()  # 합쳐서 반환

def clip_text(text: str, max_chars: int) -> Tuple[str, bool]:
    if len(text) <= max_chars:  # 제한 이하
        return text, False  # 그대로
    return text[:max_chars], True  # 자르고 표시
