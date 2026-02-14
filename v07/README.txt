폴더 설계d

/v06
    /message
     - messenger.py : Site 받아 data/crawler에 넘김. 1page를 받음. data/db_manager에 넘겨 새 공지 확인. 다시 crawler에 넘겨 본문 받고 
                      형식대로 가공 후 출력.
    /data
     - db_manager.py : 엔진&세션 생성, messenger에서 공지 목록 받아 대조 + 새 공지 목록 저장 및 반환.
     - crawler.py : 공지 목록 크롤러 / 본문 크롤러 제공.
     
    - models.py : Notice 클래스 정의. 필드는 url, title, data / Site 클래스 정의. 필드는 url, parsing_key, discord_channel
    - config.py : 환경변수(dicord_bot_token, db_path, request_header, discord_guild) +  Site 딕셔너리 저장.
    - bot.py : discord와 연결 + 실행.
    - notices.db