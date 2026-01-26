from app.schemas import SummaryDoc  # 입력 타입

def build_nested_for_ui(doc: SummaryDoc) -> list[dict]:
    out: list[dict] = []  # 최종 UI 데이터
    for sec in doc.sections:  # 섹션 순회
        bullets: list[dict] = []  # 최상위 불릿들
        current: dict | None = None  # 하위가 붙을 대상
        for b in sec.bullets:  # 불릿 순회
            if b.level == 0:  # 최상위
                current = {"text": b.text, "sub": []}  # 새 항목
                bullets.append(current)  # 추가
            else:  # 하위
                if current is None:  # 최상위 없이 하위가 나오면
                    current = {"text": "(요약)", "sub": []}
                    bullets.append(current)
                current["sub"].append(b.text)  # 하위 추가
        out.append({"title": sec.title, "bullets": bullets})  # 각 섹션에 대해 [{"title", ["level0","level1~3"]] 형태로 저장.
    return out
