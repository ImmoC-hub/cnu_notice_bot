from pydantic import BaseModel

class SummaryPage(BaseModel):
    title : str = "(example)"
    date : str = "20xx.xx.xx"
    description : str = "(example)"
    deadline : str|None = None
    url : str = "sample"
