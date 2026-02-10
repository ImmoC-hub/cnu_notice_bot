import os
from dotenv import load_dotenv
from dataclasses import dataclass

load_dotenv()

@dataclass(frozen=True)
class Setting:
    dicord_bot_token:str
    db_path:str
    request_headers:str
    guild_id:str

@dataclass(frozen=True)