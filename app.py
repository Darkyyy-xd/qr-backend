# app.py
import uuid, datetime, os, json
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
import firebase_admin
from firebase_admin import credentials, firestore

# ---- CONFIG ----
# Put your serviceAccountKey.json at config/serviceAccountKey.json
SERVICE_ACCOUNT_PATH = "config/serviceAccountKey.json"
# Development convenience: set DEV_MODE=1 to skip auth checks (prototype)
DEV_MODE = os.environ.get("DEV_MODE", "1") == "1"

# ---- INIT FIREBASE ----
cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
firebase_admin.initialize_app(cred)
db = firestore.client()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # change to your frontend origin in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# helper - get UTC now
def now_utc():
    return datetime.datetime.utcnow()

# ---- TEACHER: generate QR token (phase 1 or 2) ----
@app.post("/teacher/generate_qr")
async def generate_qr(request: Request):
    body = await request.json()
    session_id = body.get("session_id")
    phase = int(body.get("phase", 1))  # 1 or 2

    if not session_id or phase not in (1,2):
        raise HTTPException(status_code=400, detail="Provide session_id and phase (1 or 2).")

    token = str(uuid.uuid4())
    created = now_utc()
    expires = created + datetime.timedelta(minutes=1)  # valid for 1 minute

    doc_id = f"{session_id}_phase{phase}"
    db.collection("qr_codes").document(doc_id).set({
        "session_id": session_id,
        "phase": phase,
        "token": token,
        "created_at": created.isoformat(),
        "expires_at": expires.isoformat()
    })

    return {"session_id": session_id, "phase": phase, "token": token, "expires_at": expires.isoformat()}

# ---- STUDENT: scan QR ----
@app.post("/student/scan_qr")
async def student_scan(request: Request):
    """
    Body JSON:
      { "session_id": "...", "token": "...", "student_uid": "student1" }
    """
    body = await request.json()
    session_id = body.get("session_id")
    token = body.get("token")
    student_uid = body.get("student_uid", "dev_student")  # for dev if you don't use auth

    if not session_id or not token:
        raise HTTPException(status_code=400, detail="Provide session_id and token.")

    # locate token doc (phase1 or phase2)
    doc1_ref = db.collection("qr_codes").document(f"{session_id}_phase1")
    doc2_ref = db.collection("qr_codes").document(f"{session_id}_phase2")

    doc1 = doc1_ref.get()
    doc2 = doc2_ref.get()

    matched_phase = None
    matched_doc_ref = None

    if doc1.exists and doc1.to_dict().get("token") == token:
        matched_phase = 1
        matched_doc_ref = doc1_ref
        matched_doc = doc1.to_dict()
    elif doc2.exists and doc2.to_dict().get("token") == token:
        matched_phase = 2
        matched_doc_ref = doc2_ref
        matched_doc = doc2.to_dict()
    else:
        # token not found
        raise HTTPException(status_code=400, detail="INVALID_TOKEN")

    # check expiry
    expires_at = datetime.datetime.fromisoformat(matched_doc["expires_at"])
    if now_utc() > expires_at:
        raise HTTPException(status_code=400, detail="EXPIRED_TOKEN")

    # PHASE 1 handling
    if matched_phase == 1:
        # create a pending marker so phase2 can check it
        pending_ref = db.collection("pending_scans").document(f"{session_id}_{student_uid}")
        pending_ref.set({
            "session_id": session_id,
            "student_uid": student_uid,
            "phase1_time": now_utc().isoformat()
        })
        return {"status":"ok","phase":1,"message":"First scan accepted. Please scan the second QR. Keep scanner locked."}

    # PHASE 2 handling: check pending exists and within allowed window
    if matched_phase == 2:
        pending_ref = db.collection("pending_scans").document(f"{session_id}_{student_uid}")
        pending_doc = pending_ref.get()
        if not pending_doc.exists:
            raise HTTPException(status_code=400, detail="SEQUENCE_ERROR: first QR not scanned")

        phase1_time = datetime.datetime.fromisoformat(pending_doc.to_dict()["phase1_time"])
        # allowed window for completing second scan (e.g., 60 minutes)
        if now_utc() - phase1_time > datetime.timedelta(minutes=60):
            # expired pending
            pending_ref.delete()
            raise HTTPException(status_code=400, detail="PHASE1_EXPIRED")

        # record attendance - simple record approach
        attendance_ref = db.collection("attendance_records").document(f"{session_id}_{student_uid}")
        attendance_ref.set({
            "session_id": session_id,
            "student_uid": student_uid,
            "marked_at": now_utc().isoformat()
        })

        # remove pending
        pending_ref.delete()
        return {"status":"ok","phase":2,"message":"Attendance marked successfully."}

# ---- SIMPLE GET to help debugging ----
@app.get("/debug/qr/{session_id}/{phase}")
def debug_get_qr(session_id: str, phase: int):
    doc = db.collection("qr_codes").document(f"{session_id}_phase{phase}").get()
    if not doc.exists:
        return {"exists": False}
    return doc.to_dict()

