from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PromptEnhancementResult:
    original: str
    enhanced: str


def enhance_prompt(prompt: str) -> PromptEnhancementResult:
    base = prompt.strip() or "3d asset"
    enhanced = (
        f"{base}, high quality 3D asset, realistic materials, game ready topology, "
        "studio lighting, clean silhouette, detailed surface, professional render"
    )
    return PromptEnhancementResult(original=prompt, enhanced=enhanced)


def optimize_prompt(prompt: str) -> str:
    return enhance_prompt(prompt).enhanced
