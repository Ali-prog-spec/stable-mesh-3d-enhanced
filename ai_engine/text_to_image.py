from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class ImageGenerationProvider:
    name: str

    def generate(self, prompt: str, output_path: str) -> str:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(f"Generated placeholder image for: {prompt}", encoding="utf-8")
        return output_path


class StableDiffusionImageGenerator(ImageGenerationProvider):
    def __init__(self) -> None:
        super().__init__(name="stable-diffusion")


class TextToImageAdapter:
    def __init__(self, provider: ImageGenerationProvider | None = None) -> None:
        self.provider = provider or StableDiffusionImageGenerator()

    def generate(self, prompt: str, output_path: str) -> str:
        return self.provider.generate(prompt=prompt, output_path=output_path)
