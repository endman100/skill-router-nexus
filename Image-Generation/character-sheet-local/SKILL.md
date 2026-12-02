---
name: character-sheet-local
description: Create a native-alpha 5×3 character sheet with local ComfyUI (Qwen Image 2.1 → Anima Ref → FeyNoBg). Use the front re-tag flow: tag → generate front → re-tag the accepted front (replaces original tags, includes shoes and legs) → remaining eight cells. Use for local turnarounds, not the API character-sheet pipeline.
---

# Character Sheet (local)

Canonical method lives in [character-sheet-prompt-pack](https://github.com/endman100/character-sheet-prompt-pack): [docs/sheet_pipeline_local.md](https://github.com/endman100/character-sheet-prompt-pack/blob/main/docs/sheet_pipeline_local.md) and [docs/front_retag_flow.md](https://github.com/endman100/character-sheet-prompt-pack/blob/main/docs/front_retag_flow.md). Keep the API `character-sheet` skill unchanged.

## Flow

1. Blend the input onto white.
2. Tag with local `wd-eva02-large-tagger-v3` only (no external tagger). Drop background tags (`table`, `hanging_light`, `forest`, `outdoors`, `indoors`, `cafe`, and similar) and pose/quality tags. Keep appearance tags. Mark held items (sword, sheath) as props.
3. Generate **front** (768×1280): Qwen single reference = original on white; Anima Ref uses the original only.
4. Re-tag the accepted front FeyNoBg on white. **This tag set replaces the original tags** and must include shoes and legwear. Write a one-line English shoe/leg description (color, type, heel height, socks/garters). Visual check of shoes overrides the tagger if they disagree.
5. Generate the other eight cells with the front-based appearance tags and shoe line: Qwen dual reference = original on white + accepted front FeyNoBg on white; Anima Ref uses the original only (never the front).
6. Compose a 3800×2011 transparent 5×3 sheet, plus white and black versions.

Cells: `front` / `profile` / `back` at 768×1280; `hands` / `feet` / `outfit` / `normal` / `happy` / `angry` at 1024×1024. Accept padded Anima/Fey sizes (896×1408 or 1152×1152).

Each cell is one end-to-end graph: Qwen Image 2.1 → official RGBA prompt → blend white → pad 64px → Anima Ref img2img (denoise 0.6) → FeyNoBg. Do not reuse earlier Qwen or intermediate images.

## Prompt rules

- Qwen and Anima prompts both carry the shoe/leg text for `feet` / `profile` / `back` / `outfit`. Close-ups `hands` / `normal` / `happy` / `angry` must not mention shoes or the lower body.
- Anima appearance tags come from the front re-tag set. Full-body and `feet` keep shoe/leg tags. Face cells keep hair, eyes, headwear, expression, and neck accessories. `outfit` keeps the upper garment and neckline accessories. `hands` keeps nails and wrist/hand accessories. Back cells must not use front-only tags such as `cleavage` or `plunging_neckline`.
- Seeds are always random (Qwen and Anima each get a seed). Record the actual seeds per cell and attempt. Do not lock seeds. On failure, retry with a new seed (max 4 attempts).

## Run

Scripts are in the prompt pack, `scripts/front_retag/`. UI graphs under `scripts/front_retag/workflows/ui/` have not been GPU-tested; use the API graphs with the runners.

```bash
python3 scripts/front_retag/filter_appearance_tags.py --raw front_tags.json --out appearance.txt
python3 scripts/front_retag/build_prompts.py --appearance appearance.txt --shoes shoes.txt --outdir prompts/front_retag
python3 scripts/front_retag/run_sheet.py --root /path/to/job --source /path/to/source_white.png
```

Reuse an accepted front with `run_sheet.py --skip-front`.

## GAZAI / endmanHome

- Get a GPU window from 台北Server 管理員 before using the GPU. Submit through the queue only. Never call `/free` while someone else has queued work.
- **GAZAI:** start your own ComfyUI on `127.0.0.1:8189` with `--cuda-device 0`. Do not touch the resident `:8188` or GPU1.
- **endmanHome:** run the same pack scripts against local ComfyUI (`COMFYUI_BASE`, default `http://127.0.0.1:8189`).
- Keep adult-oriented, gray, and NSFW character jobs out of Codex and agy-run review.

## Known issues

- Wrist and ankle accessories often drop in close-ups. Keep those tags in the matching cell; still inspect hands/feet after the run.
- Shoe color, type, or heel can drift in `profile` / `back` / `feet` after Qwen or after Anima repair. Inspect the Qwen-white stage and the final FeyNoBg against front; retry the cell with a new seed if they disagree.
