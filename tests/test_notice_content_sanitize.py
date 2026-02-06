import unittest

from bs4 import BeautifulSoup

from cnu_bot.crawler.cnu_notice import _pick_content_root, _strip_prev_next_and_meta, _extract_date_iso


class TestNoticeContentSanitize(unittest.TestCase):
    def test_strip_prev_next_and_meta_removes_meta_table(self):
        html = """
        <div class="board-view">
          <table class="view-info">
            <tr><th>작성자</th><td>홍길동</td></tr>
            <tr><th>조회수</th><td>123</td></tr>
            <tr><th>이메일</th><td>a@b.com</td></tr>
          </table>
          <div class="fr-view">
            <p>본문 내용</p>
          </div>
        </div>
        """
        out = _strip_prev_next_and_meta(html)
        self.assertNotIn("조회수", out)
        self.assertNotIn("작성자", out)
        self.assertIn("본문 내용", out)

    def test_strip_prev_next_and_meta_removes_prev_next_section(self):
        html = """
        <div class="board-view">
          <div class="fr-view">
            <p>본문 내용</p>
          </div>
          <table class="prev-next">
            <tr><th>이전글</th><td><a href="?mode=view&articleNo=1">이전 공지</a></td></tr>
            <tr><th>다음글</th><td><a href="?mode=view&articleNo=2">다음 공지</a></td></tr>
          </table>
          <div class="btn-area"><a href="?mode=list&articleLimit=10&article.offset=0">목록</a></div>
        </div>
        """
        out = _strip_prev_next_and_meta(html)
        self.assertNotIn("이전글", out)
        self.assertNotIn("다음글", out)
        self.assertNotIn("목록", out)
        self.assertIn("본문 내용", out)

    def test_pick_content_root_prefers_fr_view_and_sanitizes(self):
        page = """
        <html><head><title>게시판읽기 ( 테스트 공지 ) | CNU</title></head>
        <body>
          <div id="jwxe_main_content">
            <div class="board-view">
              <table class="view-info">
                <tr><th>작성자</th><td>홍길동</td></tr>
                <tr><th>조회수</th><td>123</td></tr>
                <tr><th>등록일</th><td>2026.02.04</td></tr>
              </table>
              <div class="fr-view">
                <p>진짜 본문</p>
                <p><a href="https://example.com/x">링크</a></p>
              </div>
              <table class="prev-next">
                <tr><th>이전글</th><td><a href="?mode=view&articleNo=1">이전 공지</a></td></tr>
              </table>
            </div>
          </div>
        </body></html>
        """
        soup = BeautifulSoup(page, "lxml")
        html = _pick_content_root(soup)
        self.assertIn("진짜 본문", html)
        self.assertNotIn("조회수", html)
        self.assertNotIn("이전글", html)
        self.assertEqual(_extract_date_iso(soup), "2026-02-04")

    def test_extract_date_iso_supports_dash_format(self):
        page = """
        <html><body>
          <div class="board-view">
            <div class="meta"><span>등록일</span><span>2026-2-4</span></div>
            <div class="fr-view"><p>본문</p></div>
          </div>
        </body></html>
        """
        soup = BeautifulSoup(page, "lxml")
        self.assertEqual(_extract_date_iso(soup), "2026-02-04")


if __name__ == "__main__":
    unittest.main()
