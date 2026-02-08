import os  # 파일/폴더 경로 처리(os.path)와 디렉터리 생성(os.makedirs)에 사용
from sqlalchemy import create_engine  # DB 엔진(연결/실행의 핵심 객체) 생성 함수
from sqlalchemy.orm import sessionmaker  # DB 세션(Session) 생성기(factory) 만들기

from .models import Base  # ORM 모델들의 메타데이터(테이블 정의)가 모여있는 Base


def ensure_dir_for_db(db_path: str) -> None:  # sqlite DB 파일을 둘 폴더가 없으면 만들어주는 함수
    folder = os.path.dirname(os.path.abspath(db_path))  # db_path를 절대경로로 바꾸고, 그 "폴더 경로"만 추출
    os.makedirs(folder, exist_ok=True)  # 폴더가 없으면 생성(이미 있으면 에러 없이 통과)


def create_engine_and_session(db_path: str):  # 엔진과 SessionLocal(sessionmaker)을 함께 생성해 반환
    ensure_dir_for_db(db_path)  # DB 파일 경로의 상위 폴더를 미리 보장(없으면 생성)
    engine = create_engine(f"sqlite:///{db_path}", echo=False)  # sqlite 파일 DB로 연결하는 엔진 생성(로그 출력 끔)
    SessionLocal = sessionmaker(  # 세션 생성기(=SessionLocal() 호출 시 세션 인스턴스 생성)
        bind=engine,  # 이 세션이 사용할 엔진 지정
        autoflush=False,  # 쿼리 전에 자동 flush(미커밋 변경사항 반영) 비활성화
        expire_on_commit=False,  # commit 후 객체 속성 만료(expire) 비활성화(commit 후에도 값 유지)
    )
    return engine, SessionLocal  # (엔진, 세션팩토리) 튜플로 반환


def init_db(engine) -> None:  # 정의된 ORM 모델들을 실제 DB에 테이블로 생성(없으면 생성)
    Base.metadata.create_all(bind=engine)  # Base에 등록된 모든 테이블을 엔진에 바인딩해서 생성
