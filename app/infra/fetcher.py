import requests  # HTTP client


def fetch_html(url: str) -> str:  # fetch HTML from URL
    headers = {  # request headers
        "User-Agent": (  # browser-like UA
             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",  # preferred language
    }
    response = requests.get(url, headers=headers, timeout=15)  # HTTP GET
    response.raise_for_status()  # raise on non-2xx
    response.encoding = response.apparent_encoding  # fix encoding
    return response.text  # return HTML text
