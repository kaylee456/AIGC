#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wan2.2 video generation FastAPI service.
Text-to-video and image-to-video endpoints.
"""

import os
import sys
import subprocess
from pathlib import Path
import shutil
import uuid
from datetime import datetime
import re
import time
from typing import Optional, List, Dict

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import uvicorn


# Configuration
CKPT_DIR = "/data/gc_llm/mllm/Wan-AI/Wan2.2-TI2V-5B"
CUDA_DEVICE = "1"
OUTPUT_DIR = "./outputs"
TEMP_DIR = "./temp"


def _ensure_dirs() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)


def _validate_generate_script() -> None:
    if not os.path.exists("generate.py"):
        raise HTTPException(
            status_code=500,
            detail="generate.py not found. Run the service from the repo root.",
        )


def extract_video_path(line: str) -> Optional[str]:
    """
    Extract the generated video path from a log line.
    Match format: "Saving generated video to xxx.mp4".
    """
    path_match = re.search(r"Saving generated video to\s+([^\s]+\.mp4)", line)
    if path_match:
        video_path = path_match.group(1).strip()
        if not os.path.isabs(video_path):
            video_path = os.path.join(os.getcwd(), video_path)
        return video_path
    return None


def _run_generation(cmd: List[str], env: Dict[str, str], start_time: float) -> str:
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        bufsize=1,
        universal_newlines=True,
    )

    output_lines: List[str] = []
    generated_video_path: Optional[str] = None

    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break

        if line:
            line = line.strip()
            if line:
                print(line)
                output_lines.append(line)

            video_path = extract_video_path(line)
            if video_path:
                generated_video_path = video_path

        time.sleep(0.01)

    return_code = process.poll()
    if return_code != 0:
        tail = "\n".join(output_lines[-200:])
        raise RuntimeError(
            f"generation failed with code {return_code}. output:\n{tail}"
        )

    if not generated_video_path or not os.path.exists(generated_video_path):
        output_files = list(Path(".").glob("*.mp4")) + list(
            Path(OUTPUT_DIR).glob("*.mp4")
        )
        output_files = [
            path
            for path in output_files
            if path.stat().st_mtime >= start_time - 5
        ]
        if not output_files:
            raise FileNotFoundError(
                "no generated mp4 found in working directory or outputs"
            )
        latest_video = max(output_files, key=lambda x: x.stat().st_mtime)
        generated_video_path = str(latest_video)

    if not os.path.isabs(generated_video_path):
        generated_video_path = os.path.abspath(generated_video_path)

    if not os.path.exists(generated_video_path):
        raise FileNotFoundError(f"generated video not found: {generated_video_path}")

    return generated_video_path


def _safe_cleanup(path: str) -> None:
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


class TextToVideoRequest(BaseModel):
    prompt: str = Field(..., description="Prompt for video generation")
    size: str = Field("1280*704", description="Output resolution")
    negative_prompt: str = Field("", description="Negative prompt")


class VideoResponse(BaseModel):
    output_path: str
    output_filename: str
    source_filename: str
    resolution: str
    prompt: str
    negative_prompt: str = ""
    input_image: Optional[str] = None


app = FastAPI(title="Wan2.2 Video Generation API")


@app.get("/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/outputs/{filename}")
def get_output_file(filename: str) -> FileResponse:
    file_path = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="file not found")
    return FileResponse(file_path, media_type="video/mp4", filename=filename)


@app.post("/generate/text", response_model=VideoResponse)
def generate_text_to_video(request: TextToVideoRequest) -> VideoResponse:
    _ensure_dirs()
    _validate_generate_script()

    if not request.prompt or not request.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = f"t2v_{timestamp}_{uuid.uuid4().hex[:8]}.mp4"

    cmd = [
        sys.executable,
        "generate.py",
        "--task",
        "ti2v-5B",
        "--size",
        request.size,
        "--ckpt_dir",
        CKPT_DIR,
        "--offload_model",
        "True",
        "--convert_model_dtype",
        "--t5_cpu",
        "--prompt",
        request.prompt,
    ]

    if request.negative_prompt and request.negative_prompt.strip():
        cmd.extend(["--negative_prompt", request.negative_prompt])

    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = CUDA_DEVICE

    start_time = time.time()
    try:
        generated_video_path = _run_generation(cmd, env, start_time)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    output_path = os.path.join(OUTPUT_DIR, video_name)
    try:
        shutil.copy(generated_video_path, output_path)
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"failed to copy output: {exc}"
        ) from exc

    if not os.path.exists(output_path):
        raise HTTPException(status_code=500, detail="output file not found after copy")

    return VideoResponse(
        output_path=output_path,
        output_filename=video_name,
        source_filename=os.path.basename(generated_video_path),
        resolution=request.size,
        prompt=request.prompt,
        negative_prompt=request.negative_prompt or "",
    )


@app.post("/generate/image", response_model=VideoResponse)
def generate_image_to_video(
    prompt: str = Form(...),
    image: UploadFile = File(...),
    size: str = Form("1280*704"),
    negative_prompt: str = Form(""),
) -> VideoResponse:
    _ensure_dirs()
    _validate_generate_script()

    if not prompt or not prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = Path(image.filename).suffix if image.filename else ".png"
    temp_image = os.path.join(
        TEMP_DIR, f"input_{timestamp}_{uuid.uuid4().hex[:8]}{suffix}"
    )

    try:
        with open(temp_image, "wb") as handle:
            shutil.copyfileobj(image.file, handle)
    except Exception as exc:
        _safe_cleanup(temp_image)
        raise HTTPException(status_code=500, detail=f"failed to save image: {exc}") from exc
    finally:
        try:
            image.file.close()
        except Exception:
            pass

    video_name = f"i2v_{timestamp}_{uuid.uuid4().hex[:8]}.mp4"

    cmd = [
        sys.executable,
        "generate.py",
        "--task",
        "ti2v-5B",
        "--size",
        size,
        "--ckpt_dir",
        CKPT_DIR,
        "--offload_model",
        "True",
        "--convert_model_dtype",
        "--t5_cpu",
        "--image",
        temp_image,
        "--prompt",
        prompt,
    ]

    if negative_prompt and negative_prompt.strip():
        cmd.extend(["--negative_prompt", negative_prompt])

    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = CUDA_DEVICE

    start_time = time.time()
    try:
        generated_video_path = _run_generation(cmd, env, start_time)
    except Exception as exc:
        _safe_cleanup(temp_image)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    output_path = os.path.join(OUTPUT_DIR, video_name)
    try:
        shutil.copy(generated_video_path, output_path)
    except Exception as exc:
        _safe_cleanup(temp_image)
        raise HTTPException(
            status_code=500, detail=f"failed to copy output: {exc}"
        ) from exc
    finally:
        _safe_cleanup(temp_image)

    if not os.path.exists(output_path):
        raise HTTPException(status_code=500, detail="output file not found after copy")

    return VideoResponse(
        output_path=output_path,
        output_filename=video_name,
        source_filename=os.path.basename(generated_video_path),
        resolution=size,
        prompt=prompt,
        negative_prompt=negative_prompt or "",
        input_image=image.filename or os.path.basename(temp_image),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8092, help="server port")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="server host")
    args = parser.parse_args()

    print("Starting Wan2.2 FastAPI service...")
    print(f"Model path: {CKPT_DIR}")
    print(f"GPU: {CUDA_DEVICE}")
    print(f"Output dir: {OUTPUT_DIR}")
    print(f"URL: http://{args.host}:{args.port}")

    if not os.path.exists(CKPT_DIR):
        print(f"Warning: model path does not exist: {CKPT_DIR}")

    if not os.path.exists("generate.py"):
        print("Error: generate.py not found. Run from repo root.")
        sys.exit(1)

    uvicorn.run(app, host=args.host, port=args.port)
