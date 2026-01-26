import os  # 환경변수 읽기/OS 기능 사용
from fastapi import FastAPI, Request, UploadFile, File, HTTPException  # FastAPI 구성요소(앱/요청/업로드/예외)
from fastapi.responses import HTMLResponse  # HTML 응답 타입
from fastapi.templating import Jinja2Templates  # Jinja2 템플릿 렌더링

from pypdf import PdfReader  # PDF 읽기/텍스트 추출
from io import BytesIO  # 바이트 데이터를 파일처럼 다루는 스트림

from langchain_text_splitters import RecursiveCharacterTextSplitter  # 긴 텍스트를 chunk로 분할
from langchain_openai import ChatOpenAI  # OpenAI 모델 호출(LangChain 래퍼)
from dotenv import load_dotenv  # .env에서 환경변수 로드
load_dotenv("local.env")  # local.env 로드

app = FastAPI()  # FastAPI 앱 생성
templates = Jinja2Templates(directory="app/templates")  # 템플릿 폴더 지정

MAX_BYTES = 20 * 1024 * 1024  # 업로드 최대 크기(20MB)

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:  # PDF 바이트 → 추출 텍스트 문자열
    reader = PdfReader(BytesIO(pdf_bytes))  # 메모리 스트림을 PDF 리더에 전달
    texts = []  # 페이지별 텍스트 저장용
    for page in reader.pages:  # 모든 페이지 순회
        t = page.extract_text() or ""  # 페이지 텍스트 추출(없으면 빈 문자열)
        if t.strip():  # 공백만 아니면
            texts.append(t)  # 텍스트 누적
    return "\n\n".join(texts).strip()  # 페이지 텍스트 합치고 앞뒤 공백 제거

async def summarize_bullets(text: str) -> str:  # 텍스트 → bullet 요약(비동기)
    llm = ChatOpenAI(  # LLM 클라이언트 생성
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-nano"),  # 모델명(환경변수 없으면 기본값)
        temperature=0.2,  # 요약의 변동성(낮을수록 안정적)
        use_responses_api=True,  # Responses API 사용
    )

    def to_text(x) -> str:  # 응답 content를 안전하게 문자열로 변환
        """r.content가 str일 수도, list일 수도 있어서 안전하게 문자열로 통일"""  # 변환 이유 설명
        if  isinstance(x, list):  # 리스트면
            return "\n".join(str(item) for item in x)  # 각 항목을 줄바꿈으로 합침
        return str(x)  # 그 외 타입은 문자열로 변환

    splitter = RecursiveCharacterTextSplitter(  # 텍스트 분할기 생성
        chunk_size=1800,  # chunk 목표 길이(문자 기준)
        chunk_overlap=150,  # chunk 간 겹침(문맥 유지)
        separators=["\n\n", "\n", " ", ""],  # 분할 우선순위(문단→줄→공백→강제)
    )
    chunks = splitter.split_text(text)  # 텍스트를 chunk 리스트로 분할

    if not chunks:  # 추출된 텍스트가 거의 없으면
        return "• (추출된 텍스트가 거의 없습니다. 텍스트 기반 PDF인지 확인해 주세요.)"  # 안내 문구 반환

    map_prompt = (  # 각 chunk를 요약할 프롬프트(맵 단계)
        "아래 텍스트를 한국어로 핵심 bullet로 요약해 주세요.\n"  # 요약 지시
        "- 최대 6개 bullet\n"  # 개수 제한
        "- 중복 제거\n"  # 중복 제거
        "- 불필요한 수식/잡담 제거\n\n"  # 군더더기 제거
        "텍스트:\n{chunk}"  # chunk 삽입 위치
    )

    partials: list[str] = []  # chunk별 요약 저장
    for c in chunks[:30]:  # 최대 30개 chunk만 처리(비용/시간 제한)
        r = await llm.ainvoke(map_prompt.format(chunk=c))  # chunk별 요약 생성
        partials.append(to_text(r.content))  # 결과를 문자열로 저장

    combined = "\n\n".join(partials)  # chunk 요약들을 합침

    reduce_prompt = (  # 합친 요약들을 최종 요약으로 압축(리듀스 단계)
        "아래는 문서 일부들의 요약입니다. 전체 문서를 대표하는 최종 요약을 bullet로 만들어 주세요.\n"  # 최종 요약 지시
        "- 8~12개 bullet\n"  # 최종 bullet 범위
        "- 중요한 수치/날짜/결론 우선\n"  # 중요정보 우선
        "- 가능하면 주제별로 묶어서 bullet 순서 구성\n\n"  # 주제별 그룹화
        f"요약들:\n{combined}"  # 앞의 요약들 삽입
    )
    final = await llm.ainvoke(reduce_prompt)  # 최종 요약 생성
    return to_text(final.content)  # 최종 요약 문자열 반환

@app.get("/", response_class=HTMLResponse)  # GET / 요청 처리(HTML 반환)
async def home(request: Request):  # 홈 핸들러
    return templates.TemplateResponse("index.html", {"request": request})  # index.html 렌더링

@app.post("/summarize", response_class=HTMLResponse)  # POST /summarize 요청 처리(HTML 반환)
async def summarize(request: Request, pdf: UploadFile = File(...)):  # PDF 업로드 받는 핸들러
    if pdf.content_type not in ("application/pdf", "application/x-pdf"):  # PDF MIME 타입 확인
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드해 주세요.")  # 아니면 400 에러

    data = await pdf.read()  # 업로드 파일을 바이트로 읽기
    if len(data) > MAX_BYTES:  # 파일 크기 제한 검사
        raise HTTPException(status_code=400, detail=f"파일이 너무 큽니다. (최대 {MAX_BYTES//1024//1024}MB)")  # 초과 시 400 에러

    text = extract_text_from_pdf_bytes(data)  # PDF에서 텍스트 추출

    # '처리 후 삭제' 정책:  # 디스크 저장 없이 메모리에서 처리한다는 설명
    # - 디스크 저장을 안 했고,  # 파일을 저장하지 않음
    # - data/text는 요청 처리 후 스코프 종료로 해제됩니다.  # 요청 끝나면 지역변수는 참조가 사라짐
    summary = await summarize_bullets(text)  # 텍스트를 bullet 요약

    return templates.TemplateResponse(  # 결과 페이지 렌더링 응답
        "result.html",  # 결과 템플릿
        {"request": request, "summary": summary},  # 템플릿 변수 주입
    )
