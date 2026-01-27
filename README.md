Phase 1) PDF 요약 웹

Presentation Layer
 - 클라이언트에게 PDF 받아서 Service Layer에 전달.
 - Service Layer 에게 요약본 받아서 클라이언트에 전달.
 
Service Layer
 - Presentation Layer에게 PDF 받아서 OpenAI agent에 프롬프트와 함께 전달.
 - OpenAI agent에게 결과 받아서 정리 후 Presentataion Layer에 전달. 

Data Access Layer (여기서는 없음.)


Model
 - Bullet : OpenAI agent는 pdf를 bullet으로 요약. 각각의 불릿은 0~3의 중요도 레벨을 가짐. (0이 메인 불릿)
 - Section : OpenAI agent는 pdf를 큰 section으로 분리 후 불릿으로 요약.
 - SummaryDoc : Section의 집합.


Phase 2) 외부 웹사이트 크롤링&요약 웹

 Presentation Layer
  - 클라이언트에게 template으로 URL 입력 받아 SL에 전달.
  - SL에서 전달받은 요약본을 template에 맞춰 클라이언트에 전달.
  - 구성
  (0) __init__.py
  (1) index.html : 주소 입력받고 결과 출력하는 동적 페이지.(Jinja2 이용.)
  (2) web.py : 라우터 등록하는 코드
    - GET "/"
    - POST "/"
  
 Service Layer
  - PL에서 전달받은 주소에 접속, 크롤링 후 이를 gpt에 전달.
  - gpt에서 전달받은 요약본을 다듬어 PL에 전달.
  (0) __init__.py
  (1) service.py : URL 에서 Beautifulsoup로 크롤링(def crolling). 이후 def summary_service에 전달. 이를 다듬어 PL에 전달.


__init__.py
main.py : FastAPI app 생성, 라우터 등록.
config.py : 환경변수 설정.
schmas.py : PL,SL 간 데이터 교류를 위한 스키마 제공.


필요 라이브러리 : fastapi(pydantic 포함), uvicorn, Jinja2, langchain_openai