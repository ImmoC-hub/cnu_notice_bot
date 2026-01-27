from fastapi import FastAPI 
from presentation import summary_page

app = FastAPI()

app.include_router(summary_page)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app",reload=True)