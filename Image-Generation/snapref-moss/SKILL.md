---
name: snapref-moss
description: 在 ComfyUI 用 SnapRef Moss PRE1 和 MOSS-Image Base，依一至四張同角色參考圖生成新場景，或查核節點、參考圖權重、取樣設定與相容性時使用。
---

# SnapRef Moss PRE1 參考圖角色一致性

## 方法

- SnapRef Moss PRE1 是 MOSS-Image Base 的角色一致性 adapter 預覽版。輸入 1–4 張同一角色的參考圖，提示詞只寫場景、姿勢、光線和鏡頭，無需訓練角色 LoRA 或描述角色外貌。PRE1 只有一種模式，角色與參考圖的畫風會一起帶入。Moss 與 Anima 版 SnapRef 是不同的 adapter，權重與節點各自專用。[作者模型卡](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1) · [作者 GitHub](https://github.com/ArcAnima/SnapRef)
- MOSS-Image 透過小型 reader LoRA 將每張參考圖各讀一次，快取 attention 的 key／value（K/V）。生成時每個 image block 多做一次 attention 讀取，以每層、每個 attention head 學到的增益將結果加回原 attention。提示詞照常編碼。[作者方法說明](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#how-it-works)

## 在 ComfyUI 使用

1. 依 Comfy-Org 的檔案配置，將 `moss_image_base_bf16.safetensors`、`qwen3.5_9b_bf16.safetensors`、`flux2-vae_small.safetensors` 分別放入 `models/diffusion_models/`、`models/text_encoders/`、`models/vae/`。作者測試 ComfyUI 0.43.0，並指出節點掛接的 MOSS-Image 程式至 0.47.0 相同。[Comfy-Org 模型頁](https://huggingface.co/Comfy-Org/MOSS-Image)
2. 將整個 `comfyui/ComfyUI-SnapRef-Moss/` 複製到 `ComfyUI/custom_nodes/` 並重啟。把 BF16 或 FP8 adapter 放入節點首次啟動建立的 `ComfyUI/models/snapref_moss/`，在節點內選取該檔。[節點 README](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/comfyui/ComfyUI-SnapRef-Moss/README.md)
3. 開啟 `workflows/snapref_moss.json`，在 **SnapRef Moss** 點選、拖放或貼上圖片。需外接圖片或遮罩時，開啟 `workflows/snapref_moss_advanced.json`，在 **SnapRef Moss (Advanced)** 接至少一路 `IMAGE` 和選用的 `MASK`（遮罩區域排除）。將 Base 與對應 VAE 接到節點，輸出的 model 經 SkipLayerGuidance 後送入取樣器。大圖縮到最多 0.5 MP，小圖維持原尺寸。[工作流](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/tree/main/workflows)
4. 透明圖可直接使用。簡易節點自動處理背景。Advanced 的 `auto` 優先採用遮罩或透明區域，其次用 isnetis，`remove` 無法取得遮罩時報錯，`keep` 保留整圖。可在 ComfyUI 的 Python 環境安裝 `onnxruntime`，讓節點首次使用時下載約 170 MB 的 isnetis。若沒有遮罩、透明區域或去背能力，`auto` 會提示並讀整張圖，原背景可能進入結果。[節點去背說明](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/comfyui/ComfyUI-SnapRef-Moss/README.md#backgrounds)
5. 作者工作流採 28 steps、CFG 4、Euler／simple，透過 `SkipLayerGuidanceDiTSimple` 在負向條件的前向運算跳過編號 22 的區塊。輸出預設 1024 × 1024，模型卡另有 832 × 1216、1216 × 832 範例。填入明確的姿勢和鏡頭後送出佇列。[作者取樣設定](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#settings) · [工作流](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/tree/main/workflows)

| 控制項 | 範圍與用途 |
| --- | --- |
| Strength | 0–2，1 為訓練設定，0 停用 adapter。控制參考圖的總影響強度。 |
| Fidelity | 0–1，1 為訓練設定。降低可讓提示詞有更多影響。換裝時先寫明新服裝，舊服裝仍保留時調到 0.5–0.75，接近 0 時角色外貌容易偏移。 |
| Weight | 每張圖 0–2，預設 1，0 排除該圖。多圖按相對權重分配 Strength。只使用一張圖時，用 Strength 調整影響。 |

## 模型與檔案

| 作者發布的 adapter | 大小（bytes） | SHA-256 |
| --- | ---: | --- |
| `snapref_moss_v1_pre1.safetensors`（BF16） | 363,411,912 | `6cb398e06bdf58772c2632e1677078ae18ec94d4caaca69c6bc7895b65e7a1ad` |
| `snapref_moss_v1_pre1_fp8.safetensors`（FP8） | 188,261,888 | `b16bf3e9b7770bcb98caa2cfc5b565465b92d30857f518d9071ed923803baf80` |

- FP8 只節省下載量和磁碟空間，節點載入時轉回 BF16。取樣的速度與記憶體用量相同，量化後出圖可能略有差異。雜湊以作者發布的檔案頁及 `SHA256SUMS` 為準。[檔案列表](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/tree/main) · [SHA256SUMS](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/SHA256SUMS)

## 訓練、限制與授權

- **作者自述**。訓練約 199,000 組同角色參考圖與目標圖配對。60% 為同繪師插畫、15% 為不同繪師插畫、10% 為官方圖配同人圖、15% 為 MOSS-Image 生成的雙格圖。訓練時遮掉參考圖背景，共 18,623 步、batch size 32，發布權重取第 15,000、16,000、17,000 步的 checkpoint 平均。[作者訓練說明](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#how-it-works)
- **作者自述、自行檢查、非 benchmark、未與其他方法比較**。作者挑選 41 張參考圖，各用 4 個提示詞與同一個 seed，Strength 和 Fidelity 均為 1。共有 163/164 張符合 CCIP 同角色門檻（距離 ≤ 0.178），平均距離 0.046。標籤器找回 85% 外貌標籤、64% 服裝標籤。[作者檢查](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#how-it-was-checked)
- **作者自述、自行檢查、非 benchmark、未與其他方法比較**。A100 在 1024 × 1024、28 步下，每張圖由 Base 的 16.0 秒增至單張或雙張參考的 17.2 秒，Fidelity 低於 1 時為 19.1 秒。adapter 約占 0.36 GB VRAM，每張參考圖約另占 0.3–1.0 GB。[作者耗時與記憶體紀錄](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#settings)
- **公開範圍**。無專屬論文（未知／未公開（2026-12-02））。完整訓練資料清單及超參數設定未知／未公開（2026-12-02）。OpenMOSS 的技術報告涵蓋底模。[MOSS-Image Base](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base) · [底模技術報告](https://arxiv.org/abs/2610.23374)
- **角色與畫風**。PRE1 的單一模式會帶入參考畫風。不同角色放進同一節點會混成一人，小配件可能消失，全身構圖裡的臉越小越容易失去相似度。提示詞需寫清楚姿勢，否則可能沿用原姿勢。浮水印或簽名也可能帶入，可先裁切或遮罩。[作者限制](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1#things-to-watch-for)
- **相容性**。作者只在 MOSS-Image Base 訓練與測試，SFT、少步版、Apple MPS、Intel XPU、`torch.compile` 的相容性未知／未公開（2026-12-02）。同一取樣器不可併用 ComfyUI 自帶的 reference latents。adapter 需用專屬節點載入，LoraLoader 與 Diffusers 皆不支援。[模型卡](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1) · [節點相容性](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/comfyui/ComfyUI-SnapRef-Moss/README.md#known-limits)
- **授權**。權重與節點採 Apache-2.0。另行下載的 isnetis 來自 skytnt/anime-seg，同採 Apache-2.0。作者聲明 SnapRef 與 OpenMOSS 團隊無隸屬關係，亦未獲其背書。使用自己有權使用的參考圖片。[LICENSE](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/LICENSE) · [isnetis 模型卡](https://huggingface.co/skytnt/anime-seg)

## 來源

- [SnapRef Moss PRE1 模型頁](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1) · [原始 README](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/README.md) · [ComfyUI 節點 README](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/blob/main/comfyui/ComfyUI-SnapRef-Moss/README.md) · [工作流](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-PRE1/tree/main/workflows)
- [作者 GitHub 專案](https://github.com/ArcAnima/SnapRef) · [作者 Ko-fi 贊助頁](https://ko-fi.com/luis3207) · [Hugging Face 試用頁](https://huggingface.co/spaces/0ppxnhximxr/snapref-moss) · [OpenMOSS 底模](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base) · [Comfy-Org 重封裝](https://huggingface.co/Comfy-Org/MOSS-Image)

## 相關 skill

- 底模選用見 [consider-moss-image](../consider-moss-image/SKILL.md)。角色名稱與外貌綁定的微調見 [train-character-identity](../../AI-Training/train-character-identity/SKILL.md)。工作流接線與節點相容性查核見 [comfyui-workflow-skill](../../ComfyUI/comfyui-workflow-skill/SKILL.md)。
