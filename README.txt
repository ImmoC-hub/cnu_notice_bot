2025 WINTER VACATION SIDE PROJECT

0.1 ** PDF 요약 웹 사이트

0.2 웹 크롤링 웹 사이트

0.3 ** 웹 크롤링&LLM요약(GPT) 웹사이트

0.4 웹 크롤링&LLM요약(Geminai) 웹사이트 (Jinja2 이용해 비주얼 개선)

0.5 ** 충남대 컴융 공지사항 크롤링 & DB 저장해 새 공지 알려주는 디스코드 챗봇  (02/10)
    - 처음부터 다시 바이브 코딩 >> 코드 리딩
    - 상호작용(목록 조회, 스크랩 등) 가능.

0.6 학사공지, 사업단소식, 학사정보, 사이버캠퍼스 공지 모두 알려주는 디스코드 챗봇 (02/11)
    - 3계층 분할.
    - 상호작용 불가. 공지 전달만.
    - 약 8개 페이지 일괄 크롤링

0.7 매일 9시, 21시에 새 공지 알려주는 디스코드 챗봇 (02/16)
    - git action 이용.
    - 본문 깨짐 현상 수정.
    * 표/이미지 송부.  >> 디스코드가 표 마크다운을 지원 안해서 포기, 이미지는 송부에 있어 큰 필요 못느낌.

0.8 24/7 챗봇. (~02/22)
    - 봇을 에이전트로서 자신의 서버에 초대 가능.
        * 봇 URL : https://discord.com/oauth2/authorize?client_id=1468497575614222397&permissions=19456&integration_type=0&scope=applications.commands+bot
    - 명령어를 통해 어떤 사이트를 크롤링 대상으로 넣을지, 어느 채널에 보낼지 정할 수 있음. (선택지 : 컴인, 사업단, 충남대, 학생생활관)

0.9 구글 캘린더랑 연동된 (~02/27)
    - 구글 계정 연동.
    - 명령어로 구글 캘린더에 일정 등록 기능 (/todo xxx xxx xxx)

1.0 (특정 사용자 한정) llm 서비스를 제공하는 챗봇. (~03/02) 
    - llm 이용 : 요약 + 캘린더 등록안 제안.

1.1 사이버캠퍼스도 크롤링 가능.

1.2 UI 대혁명


1.4 클로드 루틴 요약 수신 (deploy/routines/README.md)
    - 클라우드 루틴이 비공개 '인박스' 채널에 요약 JSON을 투척.
    - 봇이 message 이벤트로 받아 구독 채널/DM으로 대신 발송. (새로 뚫을 포트도, 새 인증도 없음)
    - 항목 id 기준으로 중복 발송을 막는다. 봇이 꺼져 있었으면 재시작 때 인박스를 훑어 따라잡는다.

1.3 슬랙으로 이사 + 라즈베리파이 이식 (PI 브랜치)
    - 디스코드 -> 슬랙(Socket Mode). 명령어 12개를 버튼 패널 하나로 통합.
    - 요약 LLM을 로컬 Ollama -> Claude API(claude-haiku-4-5)로 교체.
    - 구글 캘린더/웹서버(FastAPI) 폐기.
    - 클로드 알림 경로(claude_notify_cli.py) 삭제.
    - DB의 워크스페이스/채널 ID가 문자열로 바뀜.


[실행 방법 - 윈도우]

- run_hidden.vbs : 콘솔 창 없이 백그라운드로 실행. 출력은 logsot.log 에 쌓인다.
                   이미 실행 중이면 중복 실행하지 않는다.
                   실행하면 시스템 트레이에 아이콘이 뜬다.
                   (우클릭 : 로그 보기 / 로그 폴더 열기 / 종료)
- stop.bat       : 백그라운드로 돌고 있는 봇 종료. (트레이 메뉴의 '종료'와 동일)
- status.bat     : 실행 여부 + 최근 로그 20줄 확인.
- run.bat        : 콘솔 창을 띄우고 실행 (디버깅용).

윈도우 시작 시 자동 실행하려면 win+R 에 shell:startup 을 입력하고,
열린 폴더에 run_hidden.vbs 의 바로 가기를 넣으면 된다.


[실행 방법 - 라즈베리파이]

  sudo systemctl start   cnu-notice-bot     # 실행
  sudo systemctl stop    cnu-notice-bot     # 종료
  sudo systemctl status  cnu-notice-bot     # 상태
  journalctl -u cnu-notice-bot -f           # 로그 (logs/bot.log 에도 쌓인다)

유닛 파일은 deploy/cnu-notice-bot.service 에 있다.
트레이는 NOTICE_BOT_TRAY=0 으로 꺼져 있고, 종료는 systemd가 보내는 SIGTERM이 담당한다.


[슬랙 앱 준비 (최초 1회)]

1. api.slack.com/apps -> Create New App -> From scratch
2. Socket Mode 를 켜고 App-Level Token 생성 (스코프 connections:write)
   -> xapp- 으로 시작하는 토큰을 .env 의 SLACK_APP_TOKEN 에 넣는다.
3. OAuth & Permissions -> Bot Token Scopes 에 아래를 추가
   chat:write, chat:write.public, channels:read, groups:read,
   im:write, files:write, commands, app_mentions:read
4. Event Subscriptions 를 켜고 bot events 에 app_mention, member_joined_channel 추가
5. Slash Commands 에서 /notice 를 만든다. (.env 의 SLACK_COMMAND 와 같아야 한다)
6. Install to Workspace -> xoxb- 로 시작하는 토큰을 SLACK_BOT_TOKEN 에 넣는다.
7. 공지를 받을 채널에서 /invite @봇이름 으로 봇을 초대한다.
   -> 봇이 채널에 들어가는 순간 그 채널이 기본 채널로 자동 등록된다.

관리자 전용 버튼(지금 발송 / 사이트 등록)은 SLACK_ADMIN_TEAM_ID 에
적어둔 워크스페이스에서만 보인다. (워크스페이스 ID는 T 로 시작한다)


[라즈베리파이로 옮기기]

전제 : 64bit Raspberry Pi OS Bookworm 이상 (Python 3.11+).
       코드가 `str | None` 문법을 쓰므로 Python 3.10 미만에서는 돌지 않는다.

1) 데스크톱에서 DB 뽑기 — notices(중복 방지 기록)와 sites(셀렉터)만 옮긴다.

   powershell -ExecutionPolicy Bypass -File scripts\dump_for_pi.ps1 -DbUser <유저>

   * DB를 옮기지 않고 새로 시작하면 각 사이트 1페이지 전체가 '새 공지'로
     잡혀서 한꺼번에 발송된다. 반드시 옮길 것.

2) 파이에 PostgreSQL 설치 후 복원

   sudo apt install -y postgresql python3-venv
   sudo -u postgres createuser -P <유저>
   sudo -u postgres createdb -O <유저> notice_bot
   psql -U <유저> -h 127.0.0.1 -d notice_bot -f notices_sites.sql

3) 코드와 설정 옮기기

   git clone <저장소> ~/cnu_notice_bot
   cd ~/cnu_notice_bot && python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   # .env 는 git에 없으므로 따로 복사한 뒤 DB_PATH 를 파이 쪽 값으로 고친다.
   mkdir -p logs

4) 서비스 등록

   sudo cp deploy/cnu-notice-bot.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now cnu-notice-bot

첫 실행 때 옛 디스코드 테이블(guilds/subscriptions/scraps)이 있으면
*_discord_backup 으로 이름만 바꿔서 치워둔다. 데이터는 지우지 않는다.
