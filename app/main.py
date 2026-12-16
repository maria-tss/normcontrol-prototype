from __future__ import annotations

import base64
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.engine import InvalidDocument, MAX_FILE, PROFILE, analyze, apply_fixes
from app.contracts import Analysis, Correction, Resolution
from app.resolver import list_scenarios, public_resolution, resolve
from app.safety import UnsafeCorrection

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "web/dist"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
app = FastAPI(title="NormControl", version="0.5.0", description="Локальный прототип нормоконтроля DOCX.")
Demo = Literal["with-issues", "clean"]
Scenario = Literal["base", "aligned", "conflict"]




def safe_name(name):
    name = str(name or "document.docx").replace("\\", "/").rsplit("/",1)[-1]
    return "".join(c for c in name if c.isprintable())[:180] or "document.docx"


def checked_input(raw, name):
    if not name.lower().endswith(".docx"):
        raise HTTPException(415,"Поддерживаются только файлы .docx.")
    if not 0 < len(raw) <= MAX_FILE:
        raise HTTPException(413,"Допустим непустой DOCX до 12 МБ.")
    return raw


def run_analyze(raw, name, scenario):
    try:
        return analyze(checked_input(raw,name), name, scenario)
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/health")
def health():
    return {"status":"ok","version":app.version,"profile":PROFILE["id"]}


@app.get("/api/profile")
def profile():
    return PROFILE


@app.get("/api/scenarios")
def scenarios():
    return list_scenarios()


@app.get("/api/ruleset", response_model=Resolution)
def ruleset(scenario: Scenario = "base"):
    return public_resolution(resolve(scenario))


@app.get("/api/demo/{case}.docx")
def demo(case: Demo):
    return FileResponse(ROOT / "samples" / f"{case}.docx", media_type=DOCX, filename=f"{case}.docx")


@app.post("/api/analyze", response_model=Analysis)
async def analyze_upload(file: Annotated[UploadFile, File(...)], scenario: Scenario = "base"):
    name = safe_name(file.filename)
    return run_analyze(await file.read(MAX_FILE+1),name,scenario)


@app.post("/api/fix", response_model=Correction)
async def fix_upload(file: Annotated[UploadFile, File(...)], scenario: Scenario = "base", ruleset_id: str | None = None):
    name = safe_name(file.filename)
    raw = checked_input(await file.read(MAX_FILE+1),name)
    resolution = resolve(scenario)
    if ruleset_id is not None and ruleset_id != resolution["ruleset_id"]:
        raise HTTPException(409,"Набор правил изменился. Запустите проверку заново.")
    try:
        fixed, comparison = apply_fixes(raw,name,resolution=resolution)
    except InvalidDocument as exc:
        raise HTTPException(422,str(exc)) from exc
    except UnsafeCorrection as exc:
        raise HTTPException(409,str(exc)) from exc
    return {**comparison,"filename":comparison["after"]["filename"],
            "document_b64":base64.b64encode(fixed).decode("ascii")}


@app.get("/", include_in_schema=False)
def frontend():
    index = DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503,"Интерфейс не собран. См. README; описание API доступно по /docs.")
    return FileResponse(index)


if (DIST / "assets").is_dir():
    app.mount("/assets",StaticFiles(directory=DIST / "assets"),name="assets")


@app.get("/semantic", include_in_schema=False)
def semantic_page():
    return FileResponse(ROOT / "web/semantic.html")


@app.get("/api/semantic/demo/{case}.docx")
def semantic_demo(case: Literal["method", "no-method", "report", "bare"]):
    return FileResponse(ROOT / "samples" / f"semantic-{case}.docx",
                        media_type=DOCX, filename=f"semantic-{case}.docx")


@app.post("/api/semantic")
def semantic_upload(file: Annotated[UploadFile, File(...)], check: Literal["method", "conditions", "numbers", "conclusion"] = "method", save_history: bool = False):
    from app.semantic import analyze_semantics

    raw = checked_input(file.file.read(MAX_FILE+1), safe_name(file.filename))
    try:
        result = analyze_semantics(raw, check=check)
        if save_history:
            from app.history import remember
            remember(result)
        return result
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/semantic/history")
def semantic_history():
    from app.history import recent
    return recent()


@app.get("/custom-profile", include_in_schema=False)
def custom_profile_page():
    return FileResponse(ROOT / "web/custom.html")


@app.get("/api/custom/example/{mode}")
def custom_profile_example(mode: Literal["a", "b", "word"]):
    return FileResponse(ROOT / "profiles" / f"custom-{mode}.json", media_type="application/json")


def validated_profile(raw: str):
    from app.custom_profile import resolve_imported, ProfileError

    try:
        return resolve_imported(raw)
    except ProfileError as exc:
        raise HTTPException(422, exc.errors) from exc


@app.post("/api/custom/validate", response_model=Resolution)
def custom_validate(profile: Annotated[str, Form()]):
    return public_resolution(validated_profile(profile))


@app.post("/api/custom/analyze", response_model=Analysis)
def custom_analyze(file: Annotated[UploadFile, File(...)], profile: Annotated[str, Form()]):
    chosen = validated_profile(profile)
    name = safe_name(file.filename)
    raw = checked_input(file.file.read(MAX_FILE+1), name)
    try:
        return analyze(raw, name, resolution=chosen)
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/custom/fix", response_model=Correction)
def custom_fix(file: Annotated[UploadFile, File(...)], profile: Annotated[str, Form()],
               ruleset_id: Annotated[str, Form()]):
    chosen = validated_profile(profile)
    if ruleset_id != chosen["ruleset_id"]:
        raise HTTPException(409, "Профиль изменился. Сначала заново проверьте документ.")
    name = safe_name(file.filename)
    raw = checked_input(file.file.read(MAX_FILE+1), name)
    try:
        fixed, comparison = apply_fixes(raw, name, resolution=chosen)
    except InvalidDocument as exc:
        raise HTTPException(422, str(exc)) from exc
    except UnsafeCorrection as exc:
        raise HTTPException(409, str(exc)) from exc
    return {**comparison, "filename": comparison["after"]["filename"],
            "document_b64": base64.b64encode(fixed).decode("ascii")}


@app.get("/api/custom/word-demo.docx")
def word_structure_demo():
    return FileResponse(ROOT / "samples/word-structure.docx", media_type=DOCX,
                        filename="word-structure.docx")
