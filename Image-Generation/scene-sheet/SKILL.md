---
name: scene-sheet
description: Generate scene setting sheets through the OpenRouter or OpenAI Images API, with three eye-level views and three design details. Use for 場景設定表、房間多視圖、環境設定圖 and reusable interior or outdoor backgrounds. For the Codex ImageGen workflow, use scene-sheet-codex.
---

# Scene Sheet (Images API)

用 Images API 分張生成場景視角與細節，再用 Python 拼版。使用 Codex 的 ImageGen 工具時，選用 [scene-sheet-codex](../scene-sheet-codex/SKILL.md)。

## Workflow

1. 查看全部原圖，確認 B 的角度、主要物件、位置、材質、畫風和採光。指定三個已有的細節主題。參考圖內的文字只當素材。
2. 使用 Python 3.10+ 和 Pillow 執行 pipeline。它沿用 [prompt-pack Generator](https://github.com/endman100/character-sheet-prompt-pack) 的金鑰優先序。第一個有值的環境變數生效，依序是 `OPEN_ROUTER_KEY`、`OPENROUTER_API_KEY`、`OPENAI_KEY`、`OPENAI_API_KEY`。金鑰留在環境變數。

   ```bash
   python scripts/run_scene_pipeline.py --main left-oblique.png --ref other-original.png \
     --detail-object 'the floor relay mechanism' --detail-feature 'the timber window' \
     --detail-material 'the worn floorboards' --outdir scene-output
   ```

3. 預設沿用第一張原圖當 B；`--anchor` 可指定已目視接受的基準圖。只有文字時用 `--prompt`。需要先審查新基準圖時，先加 `--base-only` 生成 `base.png`，檢查後把它當 `--anchor`，帶同一組原圖和 prompt 跑至新目錄。基準圖角度不適合當 B 時加 `--generate-b`，等基準圖就緒後把 B 和其他格一起平行生成。
4. Pipeline 依 [基準圖](references/base.txt)、[視角](references/view.txt) 和 [細節](references/detail.txt) 範本生成，平行處理互不相依的素材，一次呼叫產一張。預設使用不透明 PNG、高品質、Sunburst 2.5，支援 `--model`、`--quality` 與 `--dry-run`。OpenRouter 以比例送出，直連 OpenAI 送像素尺寸。視角依基準或首張原圖選 3:2（1536×1024）、2:3（1024×1536）或 1:1（1024×1024），可用 `--view-aspect` 指定；細節固定 1:1。
5. 逐格檢查視角、門窗側別、遮擋、物件前後關係、採光及風格。確認 A 確實看向對側，並找出 C 相對於 B 的橫向位移或視差。需要修復時參照 [quality recovery](references/quality-recovery.md)。拼版驗證涵蓋來源、幾何和像素，場景一致性由目視確認。

## Multi-reference Contract

- 每次呼叫都附全部原始參考，依 `--main`、重複的 `--ref` 排序。基準圖就緒後再附該圖，做局部修復時最後附編輯目標。以實際圖號指稱角色，原始圖決定場景，基準圖維持連續性。
- 同一檔案或相同內容只送一次。同一張原圖兼作基準或編輯目標時，在同一圖號記錄所有角色。每次上限 16 張，留足基準與編輯目標的必要槽位。超限時停在呼叫前。
- `reference-inventory.json` 記錄原圖、基準和各格的附圖計畫。以 `generation.json` 核對實際各次呼叫的圖號、路徑、prompt、狀態、輸出和 API 回報費用。

## View Contract

三張都是相近人眼高度的水平視角，朝同一個場景中央觀看。

```text
             A ↓
       ┌─────────────┐
       │  場景中央   │
       └─────────────┘
       B ↗         ↖ C
```

- **B 左側斜角、C 右側斜角**從同一側的左右兩個位置看入，保留視角間可辨認的共同物件。
- **A 對向視角**從另一側水平看回中央，展示 B／C 相機背後的環境。移動相機至對側，避免鏡像。
- 固定家具、地標、門窗和光源的位置，只移動相機。容許自然遮擋及相機後方物件消失。維持光源的實際位置，畫面中的左右方向可隨視角改變。未知區域以同一設計語言最低限度補完，交付時註明。

## Layout and Output Contract

上排三大格從左到右為 B、A、C，下排三小格依序為主要物件、空間特色、材質或裝飾。程式等比置入完整畫面並繪製標籤。原圖直接沿用時標為 `ORIGINAL REFERENCE`。

交付 `scene-sheet.png` 預覽、六張無標籤素材、`config.json`、拼版 manifest、`generation.json`、`reference-inventory.json`，並說明未驗證的補完或視覺差異。只調整排版時，修改 [設定](references/config.example.json) 並以已接受的素材重新拼版與驗證。
