from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import ASSETS_DIR, CORS_ORIGINS, UPLOADS_DIR
from app.database import Base, SessionLocal, engine
from app.models import AcademicYear, Role, SchoolClass, User
from app.routers import admin, auth, parent, partner, public, staff, student, teacher
from app.security import hash_password
from app.seed import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        for stmt in (
            "ALTER TABLE examinations ADD COLUMN IF NOT EXISTS results_declared_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS watermark_text VARCHAR(120)",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS admin_approved BOOLEAN NOT NULL DEFAULT FALSE",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS approved_by_user_id INTEGER",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS approved_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS staff_download_pin VARCHAR(16)",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS staff_downloaded_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS staff_downloaded_by VARCHAR(120)",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS staff_download_count INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS share_code VARCHAR(32)",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS quiz_link_enabled BOOLEAN NOT NULL DEFAULT TRUE",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS qpds_sent_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS qpds_unlock_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS qpds_expires_at TIMESTAMP",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS source_mode VARCHAR(24) NOT NULL DEFAULT 'MANUAL'",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS uploaded_pdf_name VARCHAR(255)",
            "ALTER TABLE question_papers ADD COLUMN IF NOT EXISTS uploaded_pdf_data TEXT",
            "ALTER TABLE partner_paper_dispatches ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS attachment_kind VARCHAR(24)",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS attachment_name VARCHAR(255)",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS attachment_mime VARCHAR(120)",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS attachment_data TEXT",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS quiz_paper_id INTEGER",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS quiz_share_code VARCHAR(32)",
            "ALTER TABLE portal_chat_messages ADD COLUMN IF NOT EXISTS quiz_title VARCHAR(200)",
            "ALTER TABLE questions ADD COLUMN IF NOT EXISTS diagram_spec JSON",
            "ALTER TABLE announcements ADD COLUMN IF NOT EXISTS image_path TEXT",
            "ALTER TABLE announcements ADD COLUMN IF NOT EXISTS reference_number VARCHAR(64)",
            "ALTER TABLE announcements ADD COLUMN IF NOT EXISTS is_official_circular BOOLEAN NOT NULL DEFAULT TRUE",
            "ALTER TABLE revaluation_requests ADD COLUMN IF NOT EXISTS scanned_copy_path TEXT",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS whatsapp_webhook_url VARCHAR(512)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS whatsapp_group_id VARCHAR(160)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS sms_webhook_url VARCHAR(512)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS telegram_bot_token VARCHAR(255)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS telegram_chat_id VARCHAR(120)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS auto_notify_group_on_events BOOLEAN NOT NULL DEFAULT TRUE",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS gemini_api_key VARCHAR(255)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS openai_api_key VARCHAR(255)",
            "ALTER TABLE institution_settings ADD COLUMN IF NOT EXISTS openai_model VARCHAR(120)",
            "ALTER TABLE payments ADD COLUMN IF NOT EXISTS status VARCHAR(24) NOT NULL DEFAULT 'VERIFIED'",
            "ALTER TABLE payments ADD COLUMN IF NOT EXISTS verified_by_user_id INTEGER",
            "ALTER TABLE payments ADD COLUMN IF NOT EXISTS verified_at TIMESTAMP",
            "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS bank_account_holder VARCHAR(120)",
            "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS bank_name VARCHAR(120)",
            "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS bank_account_number VARCHAR(64)",
            "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS bank_ifsc VARCHAR(32)",
            "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS upi_id VARCHAR(120)",
        ):
            conn.execute(text(stmt))
    db = SessionLocal()
    try:
        seed_database(db)
        staff_role = db.query(Role).filter(Role.name == "staff").first()
        if not staff_role:
            staff_role = Role(name="staff", description="AK Tuition office & academic staff account")
            db.add(staff_role)
            db.flush()
        partner_role = db.query(Role).filter(Role.name == "partner").first()
        if not partner_role:
            partner_role = Role(name="partner", description="External partner college or tuition centre account")
            db.add(partner_role)
            db.flush()
        if not db.query(User).filter(User.username == "staff1").first():
            db.add(
                User(
                    role_id=staff_role.id,
                    username="staff1",
                    email="staff1@aktp.edu.in",
                    phone="+919845001122",
                    full_name="Office Staff Coordinator",
                    password_hash=hash_password("Staff@123"),
                    is_active=True,
                )
            )
        curr_year = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
        if curr_year:
            for g_lvl, c_name in [(-1, "LKG"), (0, "UKG")]:
                if not db.query(SchoolClass).filter(SchoolClass.name == c_name).first():
                    db.add(SchoolClass(grade_level=g_lvl, name=c_name, section="A", academic_year_id=curr_year.id, capacity=45, is_active=True))
        db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="AKTP PORTAL — AK Tuition Educational Management API",
    version="1.0.0",
    description="Centralized full-stack backend connecting Admin, Teacher, Student, and Parent portals.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIST_DIR = Path(__file__).resolve().parent.parent / "web_dist"

app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

app.include_router(public.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(teacher.router)
app.include_router(staff.router)
app.include_router(partner.router)
app.include_router(student.router)
app.include_router(parent.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "AKTP PORTAL API"}


@app.get("/assets/{file_path:path}")
def serve_combined_asset(file_path: str):
    if WEB_DIST_DIR.exists():
        web_candidate = (WEB_DIST_DIR / "assets" / file_path).resolve()
        if str(web_candidate).startswith(str((WEB_DIST_DIR / "assets").resolve())) and web_candidate.is_file():
            return FileResponse(web_candidate)
    backend_candidate = (ASSETS_DIR / file_path).resolve()
    if str(backend_candidate).startswith(str(ASSETS_DIR.resolve())) and backend_candidate.is_file():
        return FileResponse(backend_candidate)
    raise HTTPException(status_code=404, detail="Asset not found")


@app.get("/{full_path:path}")
def serve_spa_frontend(full_path: str):
    if full_path.startswith("api/") or full_path == "api" or full_path.startswith("uploads/"):
        raise HTTPException(status_code=404, detail="Not found")
    if WEB_DIST_DIR.exists():
        if full_path:
            file_candidate = (WEB_DIST_DIR / full_path).resolve()
            if str(file_candidate).startswith(str(WEB_DIST_DIR.resolve())) and file_candidate.is_file():
                return FileResponse(file_candidate)
        index_file = WEB_DIST_DIR / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
    return {"status": "ok", "service": "AKTP PORTAL API"}
