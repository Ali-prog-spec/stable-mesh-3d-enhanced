from __future__ import annotations

import os
import shutil
import tempfile
import time
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import torch
import trimesh
from PIL import Image

import sf3d.utils as sf3d_utils
from sf3d.system import SF3D

COND_WIDTH = 512
COND_HEIGHT = 512
COND_DISTANCE = 1.6
COND_FOVY_DEG = 40
BACKGROUND_COLOR = [0.5, 0.5, 0.5]

c2w_cond = sf3d_utils.default_cond_c2w(COND_DISTANCE)
intrinsic, intrinsic_normed_cond = sf3d_utils.create_intrinsic_from_fov_deg(
    COND_FOVY_DEG, COND_HEIGHT, COND_WIDTH
)


def _env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def configure_torch_runtime() -> None:
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        torch.backends.cudnn.benchmark = True
    try:
        torch.set_float32_matmul_precision("high")
    except Exception:
        pass


@lru_cache(maxsize=2)
def get_model(device: str | None = None) -> SF3D:
    configure_torch_runtime()
    device = device or sf3d_utils.get_device()
    model = SF3D.from_pretrained(
        "stabilityai/stable-fast-3d",
        config_name="config.yaml",
        weight_name="model.safetensors",
    )
    model.eval()
    model.to(device)
    return model


def get_inference_device() -> str:
    configure_torch_runtime()
    device = sf3d_utils.get_device()
    if device == "cuda":
        available_vram_gb = torch.cuda.get_device_properties(0).total_memory / 1024**3
        if available_vram_gb < 8 and _env_flag("SF3D_FORCE_CPU_LOW_VRAM", False):
            print(
                f"CUDA GPU has {available_vram_gb:.1f} GB VRAM; using CPU to avoid CUDA OOM."
            )
            return "cpu"
        if available_vram_gb < 8:
            print(
                f"CUDA GPU has {available_vram_gb:.1f} GB VRAM; keeping CUDA for speed. "
                "If it OOMs, this request will retry on CPU."
            )
    return device


@lru_cache(maxsize=1)
def get_rembg_session() -> Any:
    return sf3d_utils.new_rembg_session()


def create_batch(
    input_image: Image.Image, device: str | torch.device | None = None
) -> dict[str, Any]:
    img_cond = (
        torch.from_numpy(
            np.asarray(input_image.resize((COND_WIDTH, COND_HEIGHT))).astype(np.float32)
            / 255.0
        )
        .float()
        .clip(0, 1)
    )
    if device is not None:
        img_cond = img_cond.to(device, non_blocking=True)
    mask_cond = img_cond[:, :, -1:]
    background_color = torch.as_tensor(
        BACKGROUND_COLOR, dtype=img_cond.dtype, device=img_cond.device
    )
    rgb_cond = torch.lerp(
        background_color[None, None, :], img_cond[:, :, :3], mask_cond
    )

    batch_elem = {
        "rgb_cond": rgb_cond,
        "mask_cond": mask_cond,
        "c2w_cond": c2w_cond.to(img_cond.device).unsqueeze(0),
        "intrinsic_cond": intrinsic.to(img_cond.device).unsqueeze(0),
        "intrinsic_normed_cond": intrinsic_normed_cond.to(img_cond.device).unsqueeze(0),
    }
    return {k: v.unsqueeze(0) for k, v in batch_elem.items()}


def preprocess_image(input_image_path: str) -> Image.Image:
    image = Image.open(input_image_path).convert("RGBA")
    rembg_session = None
    if image.getextrema()[3][0] == 255:
        rembg_session = get_rembg_session()
    image = sf3d_utils.remove_background(image, rembg_session)
    image = sf3d_utils.resize_foreground(image, 0.85, out_size=(COND_WIDTH, COND_HEIGHT))
    return image


def _generate_mesh_worker(
    input_image_path: str,
    output_path: str,
    texture_resolution: int = 256,
    remesh: str = "none",
    vertex_count: int = -1,
) -> None:
    start = time.time()
    image = preprocess_image(input_image_path)
    device = get_inference_device()
    model = get_model(device)

    device_type = torch.device(device).type
    with torch.inference_mode():
        with torch.autocast(
            device_type="cuda", dtype=sf3d_utils.get_autocast_dtype(device)
        ) if device_type == "cuda" else nullcontext():
            batch = create_batch(image, device=device)
            trimesh_mesh, _ = model.generate_mesh(
                batch,
                texture_resolution,
                remesh,
                vertex_count,
                bake_normal=_env_flag("SF3D_BAKE_NORMAL_MAP", False),
                bake_texture=_env_flag("SF3D_BAKE_TEXTURE", True),
            )

    mesh = trimesh_mesh[0]
    mesh_path = Path(output_path)
    mesh_path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(mesh_path), file_type="glb", include_normals=True)
    print(f"generate_mesh finished in {time.time() - start:.2f}s")


def _clamp_bake_resolution(texture_resolution: int) -> int:
    return max(256, min(512, int(texture_resolution or 256)))


def generate_mesh(
    input_image_path: str,
    prompt: str | None = None,
    texture_resolution: int | None = None,
) -> str:
    if texture_resolution is None:
        texture_resolution = int(os.getenv("SF3D_TEXTURE_RESOLUTION", "256"))
    texture_resolution = _clamp_bake_resolution(texture_resolution)
    output_path = Path(tempfile.gettempdir()) / f"mesh_{int(time.time()*1000)}.glb"
    start = time.time()
    image = preprocess_image(input_image_path)
    print(f"Background removal and preprocessing finished in {time.time() - start:.2f}s")

    device = get_inference_device()
    try:
        _generate_mesh_in_process(
            image, output_path, texture_resolution, device=device
        )
    except RuntimeError as exc:
        if device != "cuda" or "out of memory" not in str(exc).lower():
            raise
        print("CUDA out of memory; retrying this image on CPU.")
        get_model.cache_clear()
        _generate_mesh_in_process(
            image, output_path, texture_resolution, device="cpu"
        )

    return str(output_path)


def _generate_mesh_in_process(
    image: Image.Image,
    output_path: Path,
    texture_resolution: int,
    device: str,
) -> None:
    model = get_model(device)
    start = time.time()
    device_type = torch.device(device).type
    with torch.inference_mode():
        context = (
            torch.autocast(
                device_type="cuda", dtype=sf3d_utils.get_autocast_dtype(device)
            )
            if device_type == "cuda"
            else nullcontext()
        )
        with context:
            batch = create_batch(image, device=device)
            meshes, _ = model.generate_mesh(
                batch,
                texture_resolution,
                bake_normal=_env_flag("SF3D_BAKE_NORMAL_MAP", False),
                bake_texture=_env_flag("SF3D_BAKE_TEXTURE", True),
            )

    meshes[0].export(str(output_path), file_type="glb", include_normals=True)
    print(f"Model generation and export finished in {time.time() - start:.2f}s")


def optimize_mesh(model_path: str, quality: str = "medium") -> str:
    quality_map = {"low": 0.75, "medium": 1.0, "high": 1.25}
    scale = quality_map.get(quality, 1.0)
    if scale == 1.0:
        return model_path

    mesh = trimesh.load(model_path, force="scene")
    if hasattr(mesh, "apply_scale"):
        mesh.apply_scale(scale)

    output_path = Path(tempfile.gettempdir()) / f"optimized_{Path(model_path).stem}.glb"
    mesh.export(str(output_path), file_type="glb", include_normals=True)
    return str(output_path)


def export_model(
    model_path: str, texture_resolution: int = 1024, export_obj: bool | None = None
) -> str:
    output_dir = Path("outputs").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = int(time.time() * 1000)
    glb_path = output_dir / f"exported_{timestamp}.glb"
    obj_path = output_dir / f"exported_{timestamp}.obj"

    # Copy binary GLB directly to output directory to preserve PBR textures
    shutil.copyfile(model_path, glb_path)

    if export_obj is None:
        export_obj = _env_flag("SF3D_EXPORT_OBJ", False)
    if export_obj:
        try:
            loaded = trimesh.load(model_path, force="scene")
            if isinstance(loaded, trimesh.Scene):
                loaded = loaded.dump(concatenate=True)
            loaded.export(str(obj_path), file_type="obj")
        except Exception as exc:
            print(f"Warning: OBJ export fallback notice: {exc}")

    return str(glb_path)

