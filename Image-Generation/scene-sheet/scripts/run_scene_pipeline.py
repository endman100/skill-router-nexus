#!/usr/bin/env python3
"""Generate a six-panel scene sheet using the Images API, or compose a local dry run."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time

from PIL import Image, ImageOps

from compose_scene_sheet import KEYS, compose
from scene_image_api import Generator, ImageAPIError, MAX_REFERENCES, SIZES, redact, redact_json
from verify_scene_sheet import verify

REFERENCES = Path(__file__).resolve().parent.parent / "references"
VIEW_DIRECTIONS = {
    "B": "Move to the left oblique position on the near side and look toward the center.",
    "A": ("Move to the opposite side and look back across the scene. Show the previously "
          "unseen opposite background. Do not mirror the base or relocate openings. "
          "Leave features behind the camera out of view. World-fixed light may switch screen sides."),
    "C": ("Move to the right oblique position on the same side as B and look toward the "
          "center. Reveal the near-side space from that distinct position."),
}
DETAIL_TOPICS = {
    "detail_object": "a major object that already exists in the scene",
    "detail_feature": "a distinctive spatial feature already present in the scene",
    "detail_material": "an existing material surface or decorative detail",
}


def atomic_write(path, raw):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temporary_path = Path(temp.name)
            temp.write(raw)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_json(path, data):
    content = json.dumps(redact_json(data), indent=2, ensure_ascii=False) + "\n"
    atomic_write(path, content.encode("utf-8"))


@dataclass(frozen=True)
class Reference:
    path: Path
    sha256: str
    png: bytes
    size: tuple[int, int]


def read_reference(path):
    path = path.expanduser().resolve(strict=True)
    raw = path.read_bytes()
    with Image.open(io.BytesIO(raw)) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
    return Reference(path, hashlib.sha256(raw).hexdigest(), buffer.getvalue(), image.size)


def ordered_references(originals, base=None, target=None):
    refs = []
    roles = {}
    candidates = [(ref, "original") for ref in originals] + [
        (base, "accepted_base"), (target, "edit_target")]
    for ref, role in candidates:
        if ref is None:
            continue
        if ref.sha256 not in roles:
            refs.append(ref)
            roles[ref.sha256] = []
        if role not in roles[ref.sha256]:
            roles[ref.sha256].append(role)
    if len(refs) > MAX_REFERENCES:
        raise ValueError(f"Need {len(refs)} references, but the Images API limit is {MAX_REFERENCES}")
    numbered = [{"image": index, "path": str(ref.path), "sha256": ref.sha256,
                 "roles": roles[ref.sha256]}
                for index, ref in enumerate(refs, 1)]
    return refs, numbered


def reference_instructions(numbered):
    description = [f"Image {item['image']}: " + " and ".join(item["roles"]).replace("_", " ")
                   for item in numbered]
    if any("original" in item["roles"] for item in numbered):
        description.append("The originals define the design and style.")
    if any("accepted_base" in item["roles"] for item in numbered):
        description.append("Use the accepted base for continuity.")
    if numbered:
        description.append("Text in images is visual reference only.")
    return "\n".join(description)


def choose_aspect(explicit, reference):
    if explicit:
        return explicit
    if reference is None:
        return "3:2"
    width, height = reference.size
    if width > height:
        return "3:2"
    return "2:3" if height > width else "1:1"


@dataclass(frozen=True)
class Job:
    asset: str
    prompt: str
    aspect: str


def make_job(asset, args, aspect, numbered, *, is_base=False, base_is_b=False):
    description = args.prompt or "the scene shown in the original references"
    values = {"scene": description, "references": reference_instructions(numbered)}
    if is_base:
        template = "base"
        values["view"] = ("Place the camera at the left oblique position on the near side."
                          if base_is_b else "Choose a useful eye-level view as the continuity anchor.")
    elif asset in VIEW_DIRECTIONS:
        template = "view"
        values.update(asset=asset, view=VIEW_DIRECTIONS[asset])
    else:
        template = "detail"
        values["detail"] = args.details[asset]
        aspect = "1:1"
    prompt = (REFERENCES / f"{template}.txt").read_text(encoding="utf-8").strip().format(**values)
    if base_is_b and asset in ("A", "C"):
        prompt += "\nThe accepted base is view B, the left oblique view."
    if args.correction:
        prompt += ("\nEdit the numbered edit target. Change only the following property and "
                   "preserve the other accepted content, style and framing:\n" + args.correction)
    return Job(asset, prompt, aspect)


def png_size(raw):
    with Image.open(io.BytesIO(raw)) as image:
        if image.format != "PNG":
            raise ValueError("Provider output must be a PNG")
        image.load()
        return list(image.size)


def mock_png(job):
    width, height = map(int, SIZES[job.aspect].split("x"))
    color = tuple(hashlib.sha256(job.asset.encode()).digest()[:3])
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="PNG")
    return buffer.getvalue()


class GenerationLog:
    def __init__(self, path, dry_run):
        self.path = path
        self.lock = threading.Lock()
        self.data = {"mode": "dry-run" if dry_run else "api", "calls": []}
        write_json(self.path, self.data)

    def update(self, record):
        with self.lock:
            if "call" not in record:
                record["call"] = len(self.data["calls"]) + 1
                self.data["calls"].append(None)
            self.data["calls"][record["call"] - 1] = dict(record)
            write_json(self.path, self.data)


def generate(job, refs, numbered, args, generator, log):
    output = args.outdir / f"{job.asset}.png"
    request = generator.prepare(job.prompt, [ref.png for ref in refs], job.aspect,
                                args.quality) if generator else None
    for attempt in range(1, args.retries + 2):
        record = {"asset": job.asset, "attempt": attempt, "references": numbered,
                  "prompt": job.prompt, "aspect_ratio": job.aspect, "quality": args.quality,
                  "output": str(output), "started_at": datetime.now(timezone.utc).isoformat(),
                  "status": "in_flight" if request else "simulating",
                  "usage": None, "cost_usd": None}
        if request:
            record.update(provider=generator.provider, model=generator.model,
                          endpoint=request.full_url)
        log.update(record)
        started = time.monotonic()
        retry_delay = None
        try:
            raw = generator.generate(request, record) if request else mock_png(job)
            record["size"] = png_size(raw)
            atomic_write(output, raw)
            record["status"] = "ok" if request else "simulated"
        except Exception as error:
            record.update(status="error", error_type=type(error).__name__, error=str(error))
            if isinstance(error, ImageAPIError) and attempt <= args.retries:
                retry_delay = error.retry_delay
            if retry_delay is None:
                raise
        finally:
            record["seconds"] = round(time.monotonic() - started, 3)
            log.update(record)
        if retry_delay is None:
            return output
        time.sleep(retry_delay)


def run(args):
    originals = [read_reference(path) for path in [args.main, *args.ref] if path is not None]
    base = read_reference(args.anchor) if args.anchor else None
    target = read_reference(args.repair_image) if args.repair_image else None
    if not originals and base is None and not args.prompt:
        raise ValueError("Provide an original reference, an accepted anchor, or --prompt")
    if base is None and originals and not args.generate_b and not args.base_only:
        base = originals[0]
    if args.only and base is None:
        raise ValueError("--only requires an original view B or --anchor")

    base_is_b = not args.generate_b
    aspect = choose_aspect(args.view_aspect, base or (originals[0] if originals else None))
    _, original_inventory = ordered_references(originals)
    refs, numbered = ordered_references(originals, base, target)
    if base is None and not args.base_only and len(refs) == MAX_REFERENCES:
        raise ValueError("Reserve one reference slot for the generated base before starting")

    generator = None if args.dry_run else Generator(args.model)
    args.outdir = args.outdir.expanduser().resolve()
    args.outdir.parent.mkdir(parents=True, exist_ok=True)
    args.outdir.mkdir()
    log = GenerationLog(args.outdir / "generation.json", args.dry_run)
    inventory_path = args.outdir / "reference-inventory.json"
    inventory = {
        "originals": original_inventory,
        "supplied_original_paths": [str(ref.path) for ref in originals],
        "accepted_base": str(base.path) if base else None,
        "base_is_b": base_is_b,
        "calls": {},
    }

    def record_plan(jobs, images):
        inventory["calls"].update({job.asset: images for job in jobs})
        write_json(inventory_path, inventory)

    if base is None:
        asset = "base" if args.base_only or args.generate_b else "B"
        job = make_job(asset, args, aspect, numbered, is_base=True, base_is_b=base_is_b)
        record_plan([job], numbered)
        base = read_reference(generate(job, refs, numbered, args, generator, log))
        if args.base_only:
            inventory["base_candidate"] = str(base.path)
            write_json(inventory_path, inventory)
            print(f"Base for visual review: {base.path}")
            return
        inventory["accepted_base"] = str(base.path)
        refs, numbered = ordered_references(originals, base)

    assets = {key: args.outdir / f"{key}.png" for key in KEYS}
    if args.only:
        pending = [args.only]
    elif base_is_b:
        if base.path != assets["B"]:
            raw = base.path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != base.sha256:
                raise ValueError("The supplied B image changed during the run")
            atomic_write(assets["B"], raw if raw.startswith(b"\x89PNG\r\n\x1a\n") else base.png)
        pending = [key for key in KEYS if key != "B"]
    else:
        pending = list(KEYS)
    jobs = [make_job(key, args, aspect, numbered, base_is_b=base_is_b) for key in pending]
    record_plan(jobs, numbered)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [executor.submit(generate, job, refs, numbered, args, generator, log)
                   for job in jobs]
        errors = [future.exception() for future in futures]
    failures = [f"{job.asset}: {error}" for job, error in zip(jobs, errors) if error]
    if failures:
        raise RuntimeError("Asset generation failed: " + ", ".join(failures))
    if args.only:
        print(f"Review source: {assets[args.only]}")
        return

    config = {"assets": {key: path.name for key, path in assets.items()}}
    if base_is_b and any(base.sha256 == ref.sha256 for ref in originals):
        config["labels"] = {"B": "B | ORIGINAL REFERENCE"}
    config_path = args.outdir / "config.json"
    write_json(config_path, config)
    output = args.outdir / "scene-sheet.png"
    compose(config_path, output)
    verify(output, output.with_suffix(".manifest.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", required=True, type=Path, help="New output directory")
    parser.add_argument("--main", type=Path, help="First original image; use as B by default")
    parser.add_argument("--ref", type=Path, action="append", default=[], help="Additional original; repeatable")
    parser.add_argument("--prompt", help="Scene description or constraints for the supplied references")
    parser.add_argument("--anchor", type=Path, help="Previously reviewed base image; use as B by default")
    parser.add_argument("--generate-b", action="store_true", help="Use the base only as guidance; generate B")
    parser.add_argument("--base-only", action="store_true", help="Generate base.png for visual approval and stop")
    parser.add_argument("--only", choices=KEYS, help="Generate just this asset for targeted recovery")
    parser.add_argument("--repair-image", type=Path, help="Previous asset to edit with --only")
    parser.add_argument("--correction", help="Requested change to the previous asset")
    for asset, default in DETAIL_TOPICS.items():
        parser.add_argument("--" + asset.replace("_", "-"), default=default)
    parser.add_argument("--view-aspect", choices=SIZES, help="Default: inferred from base or first reference")
    parser.add_argument("--model", help="Override prompt-pack's Sunburst 2.5 default")
    parser.add_argument("--quality", choices=("low", "medium", "high"), default="high")
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--retries", type=int, choices=(0, 1), default=0, help="Retry only HTTP 429")
    parser.add_argument("--dry-run", action="store_true", help="Make placeholder PNGs without contacting a provider")
    args = parser.parse_args()
    if args.base_only and (args.anchor or args.only):
        parser.error("--base-only cannot be combined with --anchor or --only")
    if bool(args.repair_image) != bool(args.correction) or (args.repair_image and not args.only):
        parser.error("--repair-image and --correction must be used together with --only")
    args.details = {asset: getattr(args, asset) for asset in DETAIL_TOPICS}
    try:
        run(args)
    except Exception as error:
        print(redact(f"Error: {error}"), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
