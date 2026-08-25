import os
import time
from pathlib import Path

from ai_engine.pipeline import generate_mesh, optimize_mesh, export_model


class MeshService:
    def __init__(self) -> None:
        self.output_dir = Path("outputs")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_from_image(
        self,
        input_image_path: str,
        prompt: str | None = None,
        texture_resolution: int = 256,
        mesh_quality: str = "medium",
    ) -> str:
        start = time.time()
        bake_resolution = max(256, min(512, texture_resolution))
        model_path = generate_mesh(
            input_image_path=input_image_path,
            prompt=prompt,
            texture_resolution=bake_resolution,
        )
        optimized = optimize_mesh(model_path, quality=mesh_quality)
        export_path = export_model(optimized, texture_resolution=texture_resolution)

        elapsed = time.time() - start
        print(f"Generation finished in {elapsed:.2f}s")
        return export_path
