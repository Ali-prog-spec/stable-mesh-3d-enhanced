from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel

from backend.app.database.db import get_connection
from backend.app.services.mesh_service import MeshService

router = APIRouter()
mesh_service = MeshService()


class GenerateRequest(BaseModel):
    prompt: str | None = None
    texture_resolution: int = 256
    mesh_quality: str = "medium"


class ModelRecord(BaseModel):
    id: int
    filename: str
    prompt: str | None
    created_at: str
    status: str
    output_path: str


@router.post("/generate")
async def generate_model(
    image: UploadFile = File(...),
    prompt: str = Form(default=""),
    texture_resolution: int = Form(default=256),
    mesh_quality: str = Form(default="medium"),
) -> dict[str, object]:
    upload_dir = Path("uploads").resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)

    file_name = Path(image.filename or "upload.png")
    suffix = file_name.suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
        raise HTTPException(
            status_code=415,
            detail="Unsupported image format. Please upload JPG, PNG, BMP, or WEBP.",
        )

    texture_resolution = max(256, min(512, int(texture_resolution)))

    dest = upload_dir / f"{datetime.utcnow().timestamp()}_{file_name.name}"
    content = await image.read()
    dest.write_bytes(content)

    try:
        with Image.open(dest) as opened:
            opened.verify()
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Uploaded image could not be decoded. Please use JPG or PNG.",
        ) from exc

    try:
        output = mesh_service.generate_from_image(
            input_image_path=str(dest),
            prompt=prompt,
            texture_resolution=texture_resolution,
            mesh_quality=mesh_quality,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Generation failed: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Generation failed: {exc}",
        ) from exc

    glb_filename = Path(output).name
    model_url = f"/outputs/{glb_filename}"

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO models (user_id, filename, prompt, created_at, status, output_path)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (1, dest.name, prompt, datetime.utcnow().isoformat(), "completed", output),
        )
        conn.commit()
        model_id = cursor.lastrowid

    return {
        "generated_model_id": model_id,
        "status": "completed",
        "model_url": model_url,
    }


@router.get("/models")
def list_models() -> list[dict[str, object]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, filename, prompt, created_at, status, output_path FROM models ORDER BY id DESC"
        ).fetchall()

    result = []
    for row in rows:
        d = dict(row)
        glb_filename = Path(d["output_path"]).name
        d["model_url"] = f"/outputs/{glb_filename}"
        result.append(d)

    return result


@router.get("/models/{model_id}")
def get_model(model_id: int) -> dict[str, object]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, filename, prompt, created_at, status, output_path FROM models WHERE id = ?",
            (model_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Model not found")

    output_path = Path(row["output_path"])
    glb_filename = output_path.name
    download_links = [f"/api/download/{row['id']}?format=glb"]
    if output_path.with_suffix(".obj").exists():
        download_links.append(f"/api/download/{row['id']}?format=obj")

    return {
        "id": row["id"],
        "filename": row["filename"],
        "prompt": row["prompt"],
        "created_at": row["created_at"],
        "status": row["status"],
        "model_url": f"/outputs/{glb_filename}",
        "download_links": download_links,
    }


@router.get("/download/{model_id}")
def download_model(model_id: int, format: str = "glb") -> FileResponse:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT output_path FROM models WHERE id = ?",
            (model_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Model not found")

    output_path = Path(row["output_path"])
    fmt = format.lower()
    target_path = output_path
    response_format = "glb"
    if fmt == "obj":
        obj_path = output_path.with_suffix(".obj")
        if not obj_path.exists():
            raise HTTPException(
                status_code=404,
                detail="OBJ export was not generated for this model.",
            )
        target_path = obj_path
        response_format = "obj"
    elif fmt != "glb":
        raise HTTPException(status_code=400, detail="Unsupported download format")

    if not target_path.exists():
        raise HTTPException(status_code=404, detail="Model asset not found")

    return FileResponse(
        target_path,
        filename=f"model_{model_id}.{response_format}",
        media_type="application/octet-stream",
    )

