# AI Mesh Studio Architecture

```text
User Browser
    |
    v
React Frontend (Three.js / React Three Fiber)
    |
    v
FastAPI Backend
    |-- Auth + REST endpoints
    |-- SQLite persistence
    |-- Mesh generation service
    |
    v
AI Engine Layer
    |-- stable-fast-3d integration
    |-- prompt optimization
    |-- text-to-image adapter
    |-- mesh export pipeline
    |
    v
Generated Artifacts
    |-- GLB
    |-- OBJ
    |-- texture atlas
```

## Design principles

- Keep original Stable Fast 3D as the inference engine.
- Wrap it in modular Python services instead of rewriting the model.
- Expose a clean API for frontend and automation clients.
- Keep all generated files in `outputs/` and uploads in `uploads/`.
