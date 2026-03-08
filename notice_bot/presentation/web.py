from __future__ import annotations

from fastapi import FastAPI,Request, HTTPException
from google_auth_oauthlib.flow import Flow
from fastapi.responses import RedirectResponse, HTMLResponse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urljoin
from pathlib import Path
import json


from config import settings
from service import users_service, notices_service
from models import User

KST = ZoneInfo("Asia/Seoul")

app = FastAPI()

@app.on_event("startup")
def startup():
    notices_service.init_bot()  # 또는 db_manager.init_db()

def _make_flow() -> Flow:
    return Flow.from_client_secrets_file(
        settings.client_secret_path,
        scopes=settings.google_scopes,
        redirect_uri=urljoin(settings.web_url,"oauth/google/callback")
    )

def _get_creds(user_id:str)->Credentials:
    user = users_service.get_user(user_id)

    client_secret = json.loads(Path(settings.client_secret_path).read_text(encoding="utf-8"))["web"]

    if not user:
        raise HTTPException(status_code=401, detail="Not linked. Run /구글연동 first")

    return Credentials(
        token=user.google_access_token,
        refresh_token=user.google_refresh_token,
        token_uri=client_secret["token_uri"],
        client_id=client_secret["client_id"],
        client_secret=client_secret["client_secret"],
        scopes=["https://www.googleapis.com/auth/calendar.events"]
    )


@app.get("/oauth/google/start")
def oauth_start(user_id:str):
    flow = _make_flow()
    auth_url, _state = flow.authorization_url(
        state=user_id,
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent"
    )
    return RedirectResponse(auth_url)


@app.get("/oauth/google/callback")
def oauth_callback(request: Request):
    code = request.query_params.get("code")
    user_id = request.query_params.get("state")

    if not code or not user_id:
        raise HTTPException(status_code=400, detail="Missing code/state")
    
    flow = _make_flow()
    flow.fetch_token(code=code)

    creds = flow.credentials
    linked_at = datetime.now(KST).strftime("%Y-%m-%d %H:%M")  # ✅ "2026.03.02 11:05" 형식

    user = User(
        user_id=user_id,
        google_access_token=creds.token,
        google_refresh_token=creds.refresh_token,
        google_token_expiry=creds.expiry,
        linked_at=linked_at)

    users_service.register_user(user)

    return HTMLResponse("<h1>연동 완료!</h1><p>디스코드로 돌아가 /일정추가 를 사용하세요.</p>")


@app.post("/api/create_event")
def create_event(payload: dict[str,str]):

    print("이벤트를 추가합니다...")

    user_id = int(payload["user_id"])
    title = payload["title"]
    date_sch = payload["date"]
    time_sch = payload["time"]
    duration = int(payload["duration_minutes"])

    if not user_id or not title or not date_sch or not time_sch or not duration:
        raise HTTPException(status_code=400, detail = "user_id/title/date/time required")

    try:
        start_dt = datetime.fromisoformat(f"{date_sch}T{time_sch}:00").replace(tzinfo=KST)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalied date/time format. Use YYYY-MM-DD and HH:MM")
    
    end_dt = start_dt + timedelta(minutes=duration)

    creds = _get_creds(user_id)

    service = build("calendar","v3", credentials=creds)

    event = {
        "summary":title,
        "start": {"dateTime": start_dt.isoformat(),"timeZone":"Asia/Seoul"},
        "end":{"dateTime":end_dt.isoformat(), "timeZone":"Asia/Seoul"},
    }

    created = service.events().insert(calendarId="primary", body=event).execute()

    return {"ok":True, "event_id":created.get("id"), "htmlLink":created.get("htmlLink")}