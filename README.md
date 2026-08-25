# AI Mesh Studio - Enhanced Stable Fast 3D

AI Mesh Studio is a startup-style AI platform that wraps Stable Fast 3D as the core inference engine and adds a polished application layer for image-to-3D, text-to-3D, model history, exports, and auth-powered workflows.

## Project overview

This repository preserves the original Stable Fast 3D implementation in the `sf3d/` package and keeps it as the inference engine. The new application surface adds:

- FastAPI backend with REST endpoints
- SQLite-backed metadata storage
- JWT authentication foundation
- AI pipeline wrappers under `ai_engine/`
- React + Three.js dashboard frontend
- Output management for generated GLB and OBJ assets

## Architecture

```text
User
  |
  v
React Frontend
  |
  v
FastAPI Backend
  |
  +--> Auth + model history
  +--> AI service orchestration
  +--> SQLite database
  |
  v
AI Engine
  |
  +--> Stable Fast 3D inference
  +--> Prompt optimization
  +--> Mesh optimization
  +--> Export pipeline
```

## Repository structure

```text
backend/
  app/
    main.py
    api/
    services/
    models/
    database/
    utils/
frontend/
  React app
ai_engine/
  stable-fast-3d integration and pipeline wrappers
models/
outputs/
uploads/
docs/
```

## Installation

1. Create and activate a Python virtual environment.
2. Install a CUDA-enabled PyTorch build for your NVIDIA GPU. CPU-only PyTorch will work, but generation will be much slower.
3. Install the project dependencies:

```bash
pip install -r requirements.txt
```

4. Build the local native extensions after PyTorch is installed:

```bash
pip install --no-build-isolation -r requirements-native.txt
```

5. Log in to Hugging Face after accepting access to `stabilityai/stable-fast-3d`:

```bash
huggingface-cli login
```

6. Install the optional Gradio demo dependencies:

```bash
pip install -r requirements-demo.txt
```

7. Install the optional frontend dependencies:

```bash
cd frontend
npm install
```

## GPU requirements

- Recommended: CUDA-enabled GPU with 8GB+ VRAM
- CPU fallback is supported for lower-end environments
- The Stable Fast 3D model itself remains the inference engine and should be treated as a core dependency

## Usage

### Fast direct generation

```bash
python run.py demo_files/examples/chair1.png --device cuda --fast --output-dir output_fast
```

For the fastest shape preview, skip UV unwrap and texture baking:

```bash
python run.py demo_files/examples/chair1.png --device cuda --fast --geometry-only --output-dir output_preview
```

For an image that already has a transparent/alpha background, skip background removal:

```bash
python run.py path/to/clean_rgba.png --device cuda --fast --no-remove-bg --output-dir output_fast
```

### Backend

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm run dev
```

### Stable Fast 3D original demo

```bash
python gradio_app.py
```

## Speed settings

- Use CUDA whenever available. Set `SF3D_USE_CPU=1` only when you intentionally want CPU mode.
- CUDA autocast automatically uses FP16 on RTX 20-series/Turing GPUs and BF16 on newer Ampere+ GPUs.
- The app defaults to 256px texture baking for faster previews. Use 512px for better texture detail.
- Use `--geometry-only` for the fastest CLI preview. It exports shape only, without textures.
- OBJ export is skipped by default because it requires an extra mesh load/export pass. Set `SF3D_EXPORT_OBJ=true` if you need OBJ files.
- If a very low-VRAM GPU repeatedly runs out of memory, set `SF3D_FORCE_CPU_LOW_VRAM=true`.
- Keep remeshing set to `none` for fastest generation. Triangle and quad remeshing add CPU work.

## API endpoints

- `POST /api/generate`
- `GET /api/models`
- `GET /api/models/{id}`
- `GET /api/download/{id}`
- `POST /auth/register`
- `POST /auth/login`

## Screenshots

Add screenshots under the `docs/` folder or update this section with a screenshot gallery once assets are collected.

## Future improvements

- Replace the placeholder text-to-image provider with a production image model
- Add model previews, thumbnail extraction, and background jobs
- Add versioned asset storage and cloud export support
- Add per-user quotas, billing, and team workflows

## License

See [LICENSE.md](LICENSE.md).

## Citation

This project keeps the original Stable Fast 3D research engine intact and adds a production application shell around it.

