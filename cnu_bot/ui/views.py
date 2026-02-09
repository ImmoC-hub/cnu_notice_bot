import discord  # discord.py 라이브러리 임포트
from sqlalchemy import select, delete  # SQLAlchemy에서 select/delete 쿼리 도구 임포트

from cnu_bot.crawler.cnu_notice import fetch_page1_list, fetch_notice_detail, NoticeItem  # 크롤러 함수/데이터클래스 임포트
from cnu_bot.infra.models import Notice, ImportantNotice  # ORM 모델(공지/중요공지) 임포트
from cnu_bot.utils.text import split_discord_messages, iso_to_yyyy_mm_dd_dots  # 메시지 분할/날짜 포맷 유틸 임포트


MAX_COMPONENTS = 25  # 디스코드 컴포넌트(버튼 등) 최대 개수
VIEW_TIMEOUT_SEC = 600  # 10분 타임아웃(초)


def truncate_label(s: str, max_len: int = 80) -> str:  # 버튼 라벨을 길이 제한으로 자르는 함수
    s = s.strip()  # 앞뒤 공백 제거
    if len(s) <= max_len:  # 길이가 제한 이하면
        return s  # 그대로 반환
    return s[: max_len - 1].rstrip() + "…"  # 끝에 말줄임표 붙여 잘라 반환


class NoticeButton(discord.ui.Button):  # 공지 하나를 나타내는 버튼 클래스
    def __init__(  # 생성자
        self,  # 인스턴스
        item: NoticeItem,  # 공지 아이템(목록용)
        SessionLocal,  # SQLAlchemy 세션 팩토리
        *,  # 이후는 키워드 전용 인자
        list_url: str | None = None,  # 목록 URL(메뉴로 돌아갈 때 사용)
        return_items: list[NoticeItem] | None = None,  # 상세에서 목록으로 돌아갈 때 보여줄 아이템들
        return_title: str | None = None,  # 상세에서 목록으로 돌아갈 때 제목
        return_page: int | None = None,  # 상세에서 목록으로 돌아갈 때 페이지 번호
        return_per_page: int | None = None,  # 상세에서 목록으로 돌아갈 때 페이지당 개수
    ):
        super().__init__(  # 부모(Button) 초기화
            style=discord.ButtonStyle.primary,  # 버튼 스타일: primary
            label=truncate_label(item.title),  # 버튼 라벨: 제목(길이 제한)
        )
        self.item = item  # 선택된 공지 아이템 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장
        self.list_url = list_url  # 목록 URL 저장
        self.return_items = return_items  # 복귀용 아이템 목록 저장
        self.return_title = return_title  # 복귀용 제목 저장
        self.return_page = return_page  # 복귀용 페이지 저장
        self.return_per_page = return_per_page  # 복귀용 페이지당 개수 저장

    async def callback(self, interaction: discord.Interaction):  # 버튼 클릭 시 실행되는 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연(로딩 표시)

        detail = fetch_notice_detail(self.item.url)  # 공지 상세 크롤링(동기 호출)

        # DB에 content 업데이트(Notice/Important 모두)  # DB에 본문 반영
        with self.SessionLocal() as db:  # DB 세션 열기
            n = db.get(Notice, self.item.url)  # Notice 테이블에서 PK(url)로 조회
            if n:  # 존재하면
                n.title = self.item.title  # 제목 갱신
                n.date = self.item.date_iso  # 날짜 갱신(ISO)
                n.content = detail.content_text  # 본문 갱신

            imp = db.get(ImportantNotice, self.item.url)  # ImportantNotice에서도 같은 PK로 조회
            if imp:  # 존재하면
                imp.title = self.item.title  # 제목 갱신
                imp.date = self.item.date_iso  # 날짜 갱신
                imp.content = detail.content_text  # 본문 갱신
            db.commit()  # 변경사항 커밋

        header = (  # 출력할 헤더(메타정보) 구성
            f"**공지 제목**: {detail.title}\n"  # 제목 라인
            f"**등록일**: {iso_to_yyyy_mm_dd_dots(detail.date_iso)}\n"  # 등록일(점 표기)
            f"**URL**: {detail.url}\n\n"  # URL 라인 + 공백
        )
        body = detail.content_text  # 본문 텍스트
        full = header + body  # 헤더+본문 합치기

        parts = split_discord_messages(full, limit=2000)  # 디스코드 2000자 제한에 맞춰 분할
        for i, p in enumerate(parts):  # 분할된 메시지 조각들을 순회
            if i == 0:  # 첫 조각이면
                await interaction.followup.send(  # followup으로 첫 메시지 전송
                    p,  # 내용
                    view=NoticeDetailView(  # 상세 뷰(버튼들) 부착
                        self.item,  # 현재 공지 아이템 전달
                        self.SessionLocal,  # 세션 팩토리 전달
                        list_url=self.list_url,  # 메뉴/목록 복귀용 URL
                        return_items=self.return_items,  # 목록 복귀용 아이템들
                        return_title=self.return_title,  # 목록 복귀용 제목
                        return_page=self.return_page,  # 목록 복귀용 페이지
                        return_per_page=self.return_per_page,  # 목록 복귀용 페이지당 개수
                    ),
                )
            else:  # 두 번째 조각부터는
                await interaction.followup.send(p)  # 뷰 없이 추가 메시지로 전송


class NoticeDetailView(discord.ui.View):  # 공지 상세 화면에서 쓰는 View(버튼 모음)
    def __init__(  # 생성자
        self,  # 인스턴스
        item: NoticeItem,  # 공지 아이템
        SessionLocal,  # 세션 팩토리
        *,  # 이후 키워드 전용
        list_url: str | None = None,  # 목록 URL
        return_items: list[NoticeItem] | None = None,  # 복귀용 아이템 목록
        return_title: str | None = None,  # 복귀용 제목
        return_page: int | None = None,  # 복귀용 페이지
        return_per_page: int | None = None,  # 복귀용 페이지당 개수
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)  # View 타임아웃 설정
        self.item = item  # 공지 아이템 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장
        self.list_url = list_url  # 목록 URL 저장
        self.return_items = return_items  # 복귀용 아이템 저장
        self.return_title = return_title  # 복귀용 제목 저장
        self.return_page = return_page  # 복귀용 페이지 저장
        self.return_per_page = return_per_page  # 복귀용 페이지당 개수 저장

        # 버튼 라벨/스타일은 현재 스크랩 상태에 따라 설정  # 스크랩 여부 확인
        with self.SessionLocal() as db:  # DB 세션 열기
            is_scrapped = db.get(ImportantNotice, item.url) is not None  # 중요공지에 있으면 스크랩 상태

        self.add_item(ScrapToggleButton(item, SessionLocal, is_scrapped))  # 스크랩 토글 버튼 추가

        if self.return_items is not None and self.return_title is not None:  # 목록 복귀 정보가 있으면
            self.add_item(BackToListButton(  # 목록으로 버튼 추가
                list_url=self.list_url,  # 목록 URL 전달
                items=self.return_items,  # 목록 아이템들 전달
                title=self.return_title,  # 목록 제목 전달
                page=self.return_page or 0,  # 복귀 페이지(없으면 0)
                per_page=self.return_per_page or 23,  # 페이지당 개수(없으면 23)
                SessionLocal=self.SessionLocal,  # 세션 팩토리 전달
            ))

        if self.list_url:  # list_url이 있으면
            self.add_item(BackToMenuButton(self.list_url, self.SessionLocal))  # 메뉴로 버튼 추가


class BackToListButton(discord.ui.Button):  # 상세에서 목록으로 돌아가는 버튼
    def __init__(self, *, list_url: str | None, items: list[NoticeItem], title: str, page: int, per_page: int, SessionLocal):  # 생성자
        super().__init__(style=discord.ButtonStyle.secondary, label="목록으로")  # 버튼 스타일/라벨
        self.list_url = list_url  # 목록 URL 저장
        self.items = items  # 목록 아이템들 저장
        self.title = title  # 제목 저장
        self.page = page  # 페이지 저장
        self.per_page = per_page  # 페이지당 개수 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장

    async def callback(self, interaction: discord.Interaction):  # 클릭 콜백
        view = NoticeListView(  # 목록 뷰 생성
            self.items,  # 아이템 목록
            self.SessionLocal,  # 세션 팩토리
            title=self.title,  # 제목
            list_url=self.list_url,  # list_url
            initial_page=self.page,  # 초기 페이지
            per_page=self.per_page,  # 페이지당 개수
        )
        total_pages = max(1, (len(self.items) + view.per_page - 1) // view.per_page)  # 전체 페이지 수 계산
        content = f"**{self.title}** (페이지 {view.page + 1}/{total_pages}, 총 {len(self.items)}개)"  # 표시 문자열 구성
        await interaction.response.edit_message(content=content, view=view)  # 현재 메시지를 목록 화면으로 교체


class BackToMenuButton(discord.ui.Button):  # 상세/목록에서 패널(메뉴)로 돌아가는 버튼
    def __init__(self, list_url: str, SessionLocal):  # 생성자
        super().__init__(style=discord.ButtonStyle.secondary, label="메뉴로")  # 스타일/라벨
        self.list_url = list_url  # list_url 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장

    async def callback(self, interaction: discord.Interaction):  # 클릭 콜백
        view = PanelView(self.list_url, self.SessionLocal)  # 패널 뷰 생성
        await interaction.response.edit_message(  # 현재 메시지를 패널로 교체
            content="📌 **CNU 학사공지 봇 패널** (10분 후 만료)\n원하는 버튼을 눌러주세요.",  # 안내 문구
            view=view,  # 패널 버튼들
        )


class ScrapToggleButton(discord.ui.Button):  # 스크랩/스크랩 해제 토글 버튼
    def __init__(self, item: NoticeItem, SessionLocal, is_scrapped: bool):  # 생성자
        super().__init__(  # 버튼 기본 설정
            style=discord.ButtonStyle.success if not is_scrapped else discord.ButtonStyle.danger,  # 상태에 따라 색/스타일 변경
            label="스크랩" if not is_scrapped else "스크랩 해제",  # 상태에 따라 라벨 변경
        )
        self.item = item  # 공지 아이템 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장
        self.is_scrapped = is_scrapped  # 현재 스크랩 상태 저장

    async def callback(self, interaction: discord.Interaction):  # 클릭 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연(로딩 표시)

        with self.SessionLocal() as db:  # DB 세션 열기
            if self.is_scrapped:  # 이미 스크랩된 상태면
                db.execute(delete(ImportantNotice).where(ImportantNotice.url == self.item.url))  # 중요공지에서 삭제
                db.commit()  # 커밋
                await interaction.followup.send("✅ 스크랩을 해제했습니다.")  # 안내 메시지 전송
            else:  # 스크랩이 아니라면
                # 내용이 DB에 없다면 상세 크롤링해서 저장(요구사항: 스크랩 시 중요공지에 저장)  # 스크랩 시 본문도 저장
                detail = fetch_notice_detail(self.item.url)  # 상세 크롤링

                db.merge(ImportantNotice(  # upsert(있으면 갱신, 없으면 추가)
                    url=self.item.url,  # PK
                    title=self.item.title,  # 제목
                    date=self.item.date_iso,  # 날짜(ISO)
                    content=detail.content_text,  # 본문
                ))
                db.commit()  # 커밋
                await interaction.followup.send("✅ 스크랩에 저장했습니다.")  # 안내 메시지 전송


class NoticeListView(discord.ui.View):  # 공지 목록을 버튼으로 보여주는 View
    """
    공지 목록(버튼) + 페이지네이션(이전/다음)
    - 버튼 25개 제한 때문에, 페이지당 버튼 수를 보수적으로 23개로 설정(이전/다음 2개 확보)
    """  # 클래스 설명(docstring)
    def __init__(  # 생성자
        self,  # 인스턴스
        items: list[NoticeItem],  # 표시할 공지 목록
        SessionLocal,  # 세션 팩토리
        title: str,  # 뷰 제목
        *,  # 이후 키워드 전용
        list_url: str | None = None,  # list_url
        initial_page: int = 0,  # 시작 페이지
        per_page: int = 23,  # 페이지당 표시 개수(버튼)
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)  # View 타임아웃
        self.items = items  # 공지 목록 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장
        self.page = max(0, initial_page)  # 현재 페이지(0 이상 보정)
        self.title = title  # 제목 저장
        self.list_url = list_url  # list_url 저장

        self.per_page = per_page  # 페이지당 개수 저장
        self._render()  # 초기 렌더링

    def _render(self):  # 현재 페이지 기준으로 버튼들을 다시 그리는 메서드
        self.clear_items()  # 기존 버튼/아이템 제거

        start = self.page * self.per_page  # 시작 인덱스
        end = start + self.per_page  # 끝 인덱스(미포함)
        page_items = self.items[start:end]  # 현재 페이지에 해당하는 아이템들

        for item in page_items:  # 페이지 아이템 순회
            self.add_item(NoticeButton(  # 공지 버튼 추가
                item,  # 공지 아이템
                self.SessionLocal,  # 세션 팩토리
                list_url=self.list_url,  # list_url 전달
                return_items=self.items,  # 상세에서 돌아올 전체 목록
                return_title=self.title,  # 상세에서 돌아올 제목
                return_page=self.page,  # 상세에서 돌아올 페이지
                return_per_page=self.per_page,  # 상세에서 돌아올 per_page
            ))

        # 페이지네이션 버튼  # 이전/다음 버튼 추가
        total_pages = max(1, (len(self.items) + self.per_page - 1) // self.per_page)  # 전체 페이지 수 계산

        prev_disabled = (self.page <= 0)  # 첫 페이지면 이전 비활성화
        next_disabled = (self.page >= total_pages - 1)  # 마지막 페이지면 다음 비활성화

        self.add_item(PageNavButton(label="이전", direction=-1, disabled=prev_disabled))  # 이전 버튼 추가
        self.add_item(PageNavButton(label="다음", direction=+1, disabled=next_disabled))  # 다음 버튼 추가

    async def update_message(self, interaction: discord.Interaction):  # 페이지 이동 후 메시지 갱신 메서드
        total_pages = max(1, (len(self.items) + self.per_page - 1) // self.per_page)  # 전체 페이지 수 계산
        content = f"**{self.title}** (페이지 {self.page + 1}/{total_pages}, 총 {len(self.items)}개)"  # 헤더 내용 구성
        self._render()  # 버튼 다시 렌더링
        await interaction.response.edit_message(content=content, view=self)  # 메시지 내용/뷰 갱신


class PageNavButton(discord.ui.Button):  # 페이지 이동 버튼(이전/다음)
    def __init__(self, label: str, direction: int, disabled: bool):  # 생성자
        super().__init__(style=discord.ButtonStyle.secondary, label=label, disabled=disabled)  # 버튼 설정
        self.direction = direction  # 이동 방향(-1 또는 +1) 저장

    async def callback(self, interaction: discord.Interaction):  # 클릭 콜백
        view = self.view  # 이 버튼이 속한 View 가져오기
        if not isinstance(view, NoticeListView):  # 타입이 예상과 다르면
            return  # 아무 것도 하지 않음
        view.page = max(0, view.page + self.direction)  # 페이지 번호 갱신(0 이상 보정)
        await view.update_message(interaction)  # 메시지/뷰 업데이트


class ResetConfirmView(discord.ui.View):  # DB 초기화 확인용 View(정말/취소)
    def __init__(self, SessionLocal):  # 생성자
        super().__init__(timeout=VIEW_TIMEOUT_SEC)  # 타임아웃 설정
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장

    @discord.ui.button(label="정말 초기화", style=discord.ButtonStyle.danger)  # 위험 버튼(정말 초기화)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):  # 확인 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연
        with self.SessionLocal() as db:  # DB 세션 열기
            db.execute(delete(Notice))  # Notice 테이블 전체 삭제
            db.execute(delete(ImportantNotice))  # ImportantNotice 테이블 전체 삭제
            db.commit()  # 커밋
        await interaction.followup.send("🧹 DB를 초기화했습니다.")  # 완료 메시지 전송

    @discord.ui.button(label="취소", style=discord.ButtonStyle.secondary)  # 취소 버튼
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):  # 취소 콜백
        await interaction.response.edit_message(content="취소했습니다.", view=None)  # 메시지 수정 + 뷰 제거


class PanelView(discord.ui.View):  # 봇 메인 패널(메뉴 버튼들)
    def __init__(self, list_url: str, SessionLocal):  # 생성자
        super().__init__(timeout=VIEW_TIMEOUT_SEC)  # 타임아웃 설정
        self.list_url = list_url  # 목록 URL 저장
        self.SessionLocal = SessionLocal  # 세션 팩토리 저장

    @discord.ui.button(label="공지 확인", style=discord.ButtonStyle.primary)  # 공지 동기화 버튼
    async def sync(self, interaction: discord.Interaction, button: discord.ui.Button):  # 콜백
        from cnu_bot.services.sync_service import sync_page1_notices  # 순환 참조/지연 로딩 방지용 로컬 임포트

        await interaction.response.defer(thinking=True)  # 응답 지연
        result = sync_page1_notices(self.list_url, self.SessionLocal)  # 1페이지 동기화 수행

        msg = f"✅ 동기화 완료: 새 공지 {len(result.added)}개 추가 / {result.removed_count}개 삭제 (현재 1페이지 총 {result.total_now}개)"  # 결과 요약 메시지
        if not result.added:  # 새 공지가 없으면
            await interaction.followup.send(msg)  # 요약만 전송
            return  # 종료

        view = NoticeListView(result.added, self.SessionLocal, title="새 공지 목록", list_url=self.list_url)  # 새 공지 목록 뷰 생성
        await interaction.followup.send(content=msg + "\n\n**새 공지 목록**", view=view)  # 요약 + 목록 뷰 전송

    @discord.ui.button(label="현재 1페이지 목록", style=discord.ButtonStyle.secondary)  # 현재 1페이지 보여주기 버튼
    async def page1(self, interaction: discord.Interaction, button: discord.ui.Button):  # 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연
        items = fetch_page1_list(self.list_url)  # 1페이지 목록 크롤링
        items.sort(key=lambda x: x.date_iso, reverse=True)  # 날짜 기준 내림차순 정렬
        view = NoticeListView(items, self.SessionLocal, title="현재 1페이지 공지 목록", list_url=self.list_url)  # 목록 뷰 생성
        await interaction.followup.send(content=f"**현재 1페이지 공지 목록** (총 {len(items)}개)", view=view)  # 메시지+뷰 전송

    @discord.ui.button(label="DB 저장 목록", style=discord.ButtonStyle.secondary)  # DB에 저장된 목록 버튼
    async def saved(self, interaction: discord.Interaction, button: discord.ui.Button):  # 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연
        with self.SessionLocal() as db:  # DB 세션 열기
            rows = db.scalars(select(Notice).order_by(Notice.date.desc())).all()  # Notice를 날짜 내림차순으로 전부 읽기
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]  # ORM -> NoticeItem으로 변환
        view = NoticeListView(items, self.SessionLocal, title="DB 저장 공지 목록(1페이지)", list_url=self.list_url)  # 목록 뷰 생성
        await interaction.followup.send(content=f"**DB 저장 공지 목록(1페이지)** (총 {len(items)}개)", view=view)  # 전송

    @discord.ui.button(label="스크랩 목록", style=discord.ButtonStyle.success)  # 스크랩 목록 버튼
    async def scrapped(self, interaction: discord.Interaction, button: discord.ui.Button):  # 콜백
        await interaction.response.defer(thinking=True)  # 응답 지연
        with self.SessionLocal() as db:  # DB 세션 열기
            rows = db.scalars(select(ImportantNotice).order_by(ImportantNotice.date.desc())).all()  # ImportantNotice 전부 읽기
        items = [NoticeItem(url=r.url, title=r.title, date_iso=r.date) for r in rows]  # ORM -> NoticeItem 변환
        view = NoticeListView(items, self.SessionLocal, title="스크랩(중요 공지) 목록", list_url=self.list_url)  # 뷰 생성
        await interaction.followup.send(content=f"**스크랩(중요 공지) 목록** (총 {len(items)}개)", view=view)  # 전송

    @discord.ui.button(label="DB 초기화", style=discord.ButtonStyle.danger)  # DB 초기화 버튼
    async def reset(self, interaction: discord.Interaction, button: discord.ui.Button):  # 콜백
        await interaction.response.edit_message(content="⚠️ 정말 DB를 초기화하시겠습니까?", view=ResetConfirmView(self.SessionLocal))  # 확인 뷰로 교체
