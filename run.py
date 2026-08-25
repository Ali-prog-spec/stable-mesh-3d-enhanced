import argparse
import os
from contextlib import nullcontext

import torch
from PIL import Image
from tqdm import tqdm

from sf3d.system import SF3D
from sf3d.utils import (
    get_autocast_dtype,
    get_device,
    new_rembg_session,
    remove_background,
    resize_foreground,
)


def configure_torch_runtime() -> None:
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        torch.backends.cudnn.benchmark = True
    try:
        torch.set_float32_matmul_precision("high")
    except Exception:
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "image", type=str, nargs="+", help="Path to input image(s) or folder."
    )
    parser.add_argument(
        "--device",
        default=get_device(),
        type=str,
        help=f"Device to use. If no CUDA/MPS-compatible device is found, the baking will fail. Default: '{get_device()}'",
    )
    parser.add_argument(
        "--pretrained-model",
        default="stabilityai/stable-fast-3d",
        type=str,
        help="Path to the pretrained model. Could be either a huggingface model id is or a local path. Default: 'stabilityai/stable-fast-3d'",
    )
    parser.add_argument(
        "--foreground-ratio",
        default=0.85,
        type=float,
        help="Ratio of the foreground size to the image size after background handling. Default: 0.85",
    )
    parser.add_argument(
        "--output-dir",
        default="output/",
        type=str,
        help="Output directory to save the results. Default: 'output/'",
    )
    parser.add_argument(
        "--texture-resolution",
        default=1024,
        type=int,
        help="Texture atlas resolution. Default: 1024",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Prefer speed: use 256px textures, disable remeshing, and skip normal-map baking.",
    )
    parser.add_argument(
        "--no-remove-bg",
        action="store_true",
        help="Skip rembg background removal. Best for pre-cut RGBA images.",
    )
    parser.add_argument(
        "--skip-normal-map",
        action="store_true",
        help="Skip tangent-space normal-map baking for faster texture export.",
    )
    parser.add_argument(
        "--geometry-only",
        action="store_true",
        help="Export an untextured GLB and skip UV unwrap/texture baking.",
    )
    parser.add_argument(
        "--remesh_option",
        choices=["none", "triangle", "quad"],
        default="none",
        help="Remeshing option",
    )
    parser.add_argument(
        "--target_vertex_count",
        type=int,
        help="Target vertex count. -1 does not perform a reduction.",
        default=-1,
    )
    parser.add_argument(
        "--batch_size", default=1, type=int, help="Batch size for inference"
    )
    args = parser.parse_args()

    devices = ["cuda", "mps", "cpu"]
    requested_device_type = torch.device(args.device).type
    if requested_device_type not in devices:
        raise ValueError("Invalid device. Use cuda, mps or cpu")

    if args.fast:
        args.texture_resolution = min(args.texture_resolution, 256)
        args.remesh_option = "none"
        args.target_vertex_count = -1
        args.skip_normal_map = True

    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    device = args.device
    if not (torch.cuda.is_available() or torch.backends.mps.is_available()):
        device = "cpu"
    device_type = torch.device(device).type
    configure_torch_runtime()

    print("Device used: ", device)

    model = SF3D.from_pretrained(
        args.pretrained_model,
        config_name="config.yaml",
        weight_name="model.safetensors",
    )
    model.to(device)
    model.eval()

    rembg_session_cache = [None]

    def get_rembg_session():
        if rembg_session_cache[0] is None:
            rembg_session_cache[0] = new_rembg_session()
        return rembg_session_cache[0]

    images = []
    idx = 0
    for image_path in args.image:

        def handle_image(image_path, idx):
            image = Image.open(image_path).convert("RGBA")
            if not args.no_remove_bg:
                rembg_session = (
                    get_rembg_session() if image.getextrema()[3][0] == 255 else None
                )
                image = remove_background(image, rembg_session)
            image = resize_foreground(image, args.foreground_ratio)
            os.makedirs(os.path.join(output_dir, str(idx)), exist_ok=True)
            image.save(os.path.join(output_dir, str(idx), "input.png"))
            images.append(image)

        if os.path.isdir(image_path):
            image_paths = [
                os.path.join(image_path, f)
                for f in os.listdir(image_path)
                if f.endswith((".png", ".jpg", ".jpeg"))
            ]
            for image_path in image_paths:
                handle_image(image_path, idx)
                idx += 1
        else:
            handle_image(image_path, idx)
            idx += 1

    for i in tqdm(range(0, len(images), args.batch_size)):
        image = images[i : i + args.batch_size]
        if device_type == "cuda":
            torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode():
            context = (
                torch.autocast(
                    device_type="cuda", dtype=get_autocast_dtype(device)
                )
                if device_type == "cuda"
                else nullcontext()
            )
            with context:
                mesh, glob_dict = model.run_image(
                    image,
                    bake_resolution=args.texture_resolution,
                    remesh=args.remesh_option,
                    vertex_count=args.target_vertex_count,
                    bake_normal=not args.skip_normal_map,
                    bake_texture=not args.geometry_only,
                )
        if device_type == "cuda":
            print("Peak Memory:", torch.cuda.max_memory_allocated() / 1024 / 1024, "MB")
        elif device_type == "mps":
            print(
                "Peak Memory:", torch.mps.driver_allocated_memory() / 1024 / 1024, "MB"
            )

        if len(image) == 1:
            out_mesh_path = os.path.join(output_dir, str(i), "mesh.glb")
            mesh.export(out_mesh_path, include_normals=True)
        else:
            for j in range(len(mesh)):
                out_mesh_path = os.path.join(output_dir, str(i + j), "mesh.glb")
                mesh[j].export(out_mesh_path, include_normals=True)
