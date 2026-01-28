from pydantic import BaseModel

class SummaryPage(BaseModel):
    title : str = "(example)"
    date : str = "20xx.xx.xx"
    summay : str = "(example)"
