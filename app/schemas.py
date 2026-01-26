from pydantic import BaseModel, Field  # 스키마 정의
from typing import List  # 타입 힌트

class Bullet(BaseModel):  # 불릿 하나
    level: int = Field(ge=0, le=3)  # 0=최상위, 1~3=하위
    text: str  # 내용

class Section(BaseModel):  # 섹션(큰 주제)
    title: str  # 제목
    bullets: List[Bullet]  # 불릿 목록

class SummaryDoc(BaseModel):  # 전체 요약 문서
    sections: List[Section]  # 섹션들
