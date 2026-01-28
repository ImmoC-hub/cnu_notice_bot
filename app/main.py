from fastapi import FastAPI 
from app.web.router import router

app = FastAPI()

app.include_router(router)
