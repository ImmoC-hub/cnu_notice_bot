import requests

def fetch_html(url:str): # 주어진 URL의 HTML 가져오기.
    
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",
    }

    r = requests.get(url, headers=HEADERS, timeout=15) #입력받은 URL에 주어진 헤더로 접근. timeout 넘을 시 예외발생.
    r.raise_for_status() # 상태코드 200 아닐 시 에러발생.
    r.encoding = r.apparent_encoding  # 한글 깨짐 완화
    return r.text