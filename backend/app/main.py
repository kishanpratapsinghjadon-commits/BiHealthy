from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from io import BytesIO
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fpdf import FPDF
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .ai import create_ai_note
from .models import DailyEntry, User
from .reports import DEFAULT_GOALS, build_daily_report, calculate_score, sleep_hours
from .security import create_access_token, get_current_user, hash_password, verify_password

Base.metadata.create_all(bind=engine)

app = FastAPI(title="HealthTrack AI API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EntryRequest(BaseModel):
    data: dict[str, Any]


class SettingsRequest(BaseModel):
    settings: dict[str, Any]


def json_value(raw: str | None, default: Any) -> Any:
    try:
        return json.loads(raw or "")
    except json.JSONDecodeError:
        return default


def user_settings(user: User) -> dict[str, Any]:
    return {"goals": DEFAULT_GOALS, "theme": "light", **json_value(user.settings_json, {})}


def entry_payload(entry: DailyEntry) -> dict[str, Any]:
    return {
        "date": entry.entry_date.isoformat(),
        "data": json_value(entry.data_json, {}),
        "score": entry.health_score,
        "report": json_value(entry.report_json, None),
        "updatedAt": entry.updated_at.isoformat(),
    }


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(409, "An account with this email already exists.")
    user = User(name=payload.name.strip(), email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(user.id), "user": {"name": user.name, "email": user.email}, "settings": user_settings(user)}


@app.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect.")
    return {"token": create_access_token(user.id), "user": {"name": user.name, "email": user.email}, "settings": user_settings(user)}


@app.get("/api/me")
def me(user: User = Depends(get_current_user)):
    return {"user": {"name": user.name, "email": user.email}, "settings": user_settings(user)}


@app.put("/api/settings")
def update_settings(payload: SettingsRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    existing = user_settings(user)
    merged = {**existing, **payload.settings, "goals": {**existing.get("goals", {}), **payload.settings.get("goals", {})}}
    user.settings_json = json.dumps(merged)
    db.commit()
    return {"settings": merged}


@app.get("/api/entries/{entry_date}")
def get_entry(entry_date: date, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    entry = db.scalar(select(DailyEntry).where(DailyEntry.user_id == user.id, DailyEntry.entry_date == entry_date))
    return entry_payload(entry) if entry else {"date": entry_date.isoformat(), "data": {}, "score": 0, "report": None}


@app.put("/api/entries/{entry_date}")
def save_entry(entry_date: date, payload: EntryRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    entry = db.scalar(select(DailyEntry).where(DailyEntry.user_id == user.id, DailyEntry.entry_date == entry_date))
    score = calculate_score(payload.data, user_settings(user).get("goals"))
    if not entry:
        entry = DailyEntry(user_id=user.id, entry_date=entry_date)
        db.add(entry)
    entry.data_json = json.dumps(payload.data)
    entry.health_score = score
    entry.report_json = None  # entries are editable; reports are regenerated from current data
    db.commit()
    db.refresh(entry)
    return entry_payload(entry)


@app.post("/api/reports/daily/{entry_date}")
def generate_daily_report(entry_date: date, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    entry = db.scalar(select(DailyEntry).where(DailyEntry.user_id == user.id, DailyEntry.entry_date == entry_date))
    if not entry:
        raise HTTPException(404, "Add at least one entry before generating a report.")
    report = build_daily_report(json_value(entry.data_json, {}), user_settings(user).get("goals"))
    ai_note = create_ai_note(report)
    if ai_note:
        report["aiNote"] = ai_note
    entry.health_score = report["score"]
    entry.report_json = json.dumps(report)
    db.commit()
    return report


def trend(records: list[DailyEntry], period_name: str) -> dict[str, Any]:
    points = [{"date": item.entry_date.isoformat(), "score": item.health_score, "waterMl": json_value(item.data_json, {}).get("waterMl", 0),
               "exerciseMinutes": json_value(item.data_json, {}).get("exerciseMinutes", 0),
               "sleepHours": sleep_hours(json_value(item.data_json, {}).get("bedtime"), json_value(item.data_json, {}).get("wakeTime"))}
              for item in records]
    scores = [p["score"] for p in points]
    if len(scores) < 2:
        conclusion = f"Log more days to identify a {period_name.lower()} trend."
    else:
        split = max(1, len(scores) // 2)
        earlier = sum(scores[:split]) / split
        recent = sum(scores[split:]) / max(len(scores[split:]), 1)
        direction = "improving" if recent - earlier > 4 else "declining" if earlier - recent > 4 else "remaining consistent"
        conclusion = f"Your {period_name.lower()} health score is {direction} based on logged days."
    return {"points": points, "conclusion": conclusion}


@app.get("/api/analytics")
def analytics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    records = list(db.scalars(select(DailyEntry).where(DailyEntry.user_id == user.id, DailyEntry.entry_date >= today - timedelta(days=30)).order_by(DailyEntry.entry_date)))
    weekly = [r for r in records if r.entry_date >= today - timedelta(days=6)]
    all_habits: dict[str, dict[str, int]] = {}
    for record in records:
        data = json_value(record.data_json, {})
        for key, checked in (data.get("habits") or {}).items():
            stat = all_habits.setdefault(key, {"completed": 0, "tracked": 0})
            stat["tracked"] += 1
            stat["completed"] += int(checked is True)
    ranked = sorted(({"habit": key.replace("_", " ").capitalize(), **stat, "rate": round(stat["completed"] / stat["tracked"] * 100)} for key, stat in all_habits.items()), key=lambda item: item["rate"], reverse=True)
    return {
        "weekly": trend(weekly, "Weekly"),
        "monthly": trend(records, "Monthly"),
        "mostConsistent": ranked[:3],
        "mostMissed": list(reversed(ranked[-3:])),
        "habitStats": ranked,
        "records": [entry_payload(r) for r in records],
    }


@app.get("/api/export")
def export_data(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = list(db.scalars(select(DailyEntry).where(DailyEntry.user_id == user.id).order_by(DailyEntry.entry_date)))
    return {"exportedAt": datetime.utcnow().isoformat(), "profile": {"name": user.name, "email": user.email, "settings": user_settings(user)}, "dailyRecords": [entry_payload(r) for r in records]}


@app.get("/api/reports/daily/{entry_date}/pdf")
def report_pdf(entry_date: date, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    entry = db.scalar(select(DailyEntry).where(DailyEntry.user_id == user.id, DailyEntry.entry_date == entry_date))
    if not entry:
        raise HTTPException(404, "No entry found for this date.")
    report = json_value(entry.report_json, None) or build_daily_report(json_value(entry.data_json, {}), user_settings(user).get("goals"))
    # Built-in PDF fonts are Latin-1; normalize rich UI punctuation rather than
    # allowing a report download to fail on a user's free-text notes.
    def pdf_text(value: Any) -> str:
        return str(value).replace("—", "-").replace("–", "-").encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(text=pdf_text("HealthTrack AI - Daily report"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.cell(text=pdf_text(entry_date.isoformat()), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(text=pdf_text(f"Overall health score: {report['score']}/100"), new_x="LMARGIN", new_y="NEXT")
    for title, text in report["analyses"].items():
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(text=pdf_text(title.replace("Wellbeing", " well-being").title()))
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(text=pdf_text(text))
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 11)
    pdf.multi_cell(text=pdf_text("Tomorrow's priorities"))
    pdf.set_font("Helvetica", size=11)
    for index, recommendation in enumerate(report["recommendations"], start=1):
        pdf.multi_cell(text=pdf_text(f"{index}. {recommendation}"))
    pdf.ln(3)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(text=pdf_text(report["disclaimer"]))
    content = bytes(pdf.output())
    return StreamingResponse(BytesIO(content), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="healthtrack-{entry_date}.pdf"'})
