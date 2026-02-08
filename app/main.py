from fastapi import FastAPI  # web framework entrypoint
from app.web.router import router  # app routes

app = FastAPI()  # create FastAPI app

app.include_router(router)  # register routes
