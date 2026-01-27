from pydantic import BaseModel # 스키마 정의

class Summary_page (BaseModel):
    title : str
    period : str = ""
    description : str
