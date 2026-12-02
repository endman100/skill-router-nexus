---
name: ming-image-0-2-design-layer
description: "查閱與使用 inclusionAI 的 Ming-Image-0.2-Design-Layer。用於將單張平面設計圖拆成可獨立編輯的 RGBA 圖層、按遮擋順序拆出 2D 角色部件，或用指定框提取重疊前景。"
---

# Ming-Image-0.2-Design-Layer

inclusionAI 的可編輯點陣圖層分解模型。官方標示擴散 Transformer（DiT）為 **6B** 參數。0.2 版沿用 0.1 版的推論程式與取樣設定，新增 2D 角色部件拆層與邊界框引導拆層。[官方模型卡](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer)

## 何時使用

- 既有海報、電商圖或版面需要分開移動、替換或重新合成多個元素時，用一般設計拆層。
- 2D 角色插圖需要可供後續綁定的素材時，用角色模式拆出按遮擋順序排列的頭髮、五官、肢體、衣物等部件。骨架、網格、變形與動畫由下游工具製作。
- 已知要提取的前景位置，尤其是物件互相重疊時，用指定框引導。若只需單一前景的遮罩或去背，可用分割或去背方法。
- 若交付物需要可改字的文字物件、向量形狀、群組或原生設計檔，採用具備重建與匯出的流程。平面設計可參照 [ReDesign 海報拆層](../decompose-poster-layers/SKILL.md)的重建流程。從文字生成新設計則用 [Ming-Image-0.2-Design](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design)。

## 輸入、輸出與操作

- **輸入**為單張平面影像加逐層規格。`--prompt` 接受文字或文字檔，所宣告的層數決定輸出層數。省略提示詞時，用 `--num-layers` 指定層數以產生預設請求。
- **一般拆層**可描述每層的內容、位置與順序，如把字樣、承載字樣的色塊、主體和背景分開。**角色拆層**依原圖可辨識的部件規劃，由前往後排列。兩者可先在推論程式之外用 Ling-3.2-flash 或 qwen3.8-27B 把草案改寫成逐層規格。[提示詞改寫](https://github.com/inclusionAI/Ming-Image#layer-decomposition-prompt-rewriting)
- **指定框拆層**把每個目標框直接寫進逐層規格。用 `[x1, y1, x2, y2]`（`xyxy`），各座標按 `1000×1000` 尺度正規化為 `0–999` 整數，由前景往後排列，最後一層保留剩餘背景。此模式可直接使用範本，省略提示詞改寫。[官方框提示範本](https://github.com/inclusionAI/Ming-Image/blob/main/assets/layer_samples/bbox_prompt.txt)
- **本機推論**用官方 repo 的 Python 3.10+、支援 CUDA 的 PyTorch 與相依套件。執行 `infer.py`，選擇 `inclusionAI/Ming-Image-0.2-Design-Layer` 或本機權重目錄，指定 `layer-decompose` 任務、輸入影像、提示詞或層數，以及輸出目錄。[官方操作說明](https://github.com/inclusionAI/Ming-Image#layer-decomposition-demo)
- **輸出**保留輸入長寬比。模型回傳一張排在最前的合成／全畫布影像及指定圖層。官方 CLI 略過首張，逐層儲存 `layer_01.png`、`layer_02.png` 等 RGBA PNG。[官方推論說明](https://github.com/inclusionAI/Ming-Image#layer-decomposition-demo)

## 硬體、設定與整合

- 官方驗證 **單張 CUDA GPU、80 GiB VRAM、BF16**。建議工作解析度級距 **512 或 1024**、**12** 步、**CFG 2.0**。官方範例用 FlashAttention 2，安裝後可選用。CLI 預設用 eager attention。[推論設定](https://github.com/inclusionAI/Ming-Image#inference)
- **vLLM-Omni** 是模型卡建議的部署框架。公開 recipe 的圖層範例仍指定 `Ming-Image-0.1-Design-Layer`。0.2 Layer 的版本相容性與部署實測數據為未知／未公開（2026-12-02）。[vLLM-Omni recipe](https://github.com/vllm-project/vllm-omni/blob/main/recipes/inclusionAI/Ming-Image.md)
- **ComfyUI** 官方重打包清單有 0.1 Design-Layer 與 0.2 Design；0.2 Design-Layer 的官方權重包、工作流與相容性為未知／未公開（2026-12-02）。[Comfy-Org 模型清單](https://huggingface.co/Comfy-Org/Ming-Image)
- **Diffusers** 是官方自訂推論程式的相依套件（固定為 `0.36.0`）。目標權重根目錄沒有 `model_index.json`。原生 Diffusers pipeline 或直接用 `DiffusionPipeline.from_pretrained` 載入的支援為未知／未公開（2026-12-02）。[官方相依套件](https://github.com/inclusionAI/Ming-Image/blob/main/requirements.txt) · [Diffusers 載入說明](https://huggingface.co/docs/diffusers/main/en/using-diffusers/loading)

- **Checkpoint** 以 `transformer/config.json` 的 `alignment_padding_mode=learned` 與 `multi_frame_output=true` 聲明多層輸出能力。[官方 checkpoint 規格](https://github.com/inclusionAI/Ming-Image#checkpoint-contract)

## 結果與限制

- 官方 repo 展示 **6 層**一般海報、**11 層**角色部件與 **6 層**指定框案例。官方預覽另展示單張角色圖的 **35 個子圖層**。這些是展示案例。0.2 Layer 的量化基準、可用層數上限、最低顯存、推論延遲與低顯存方案為未知／未公開（2026-12-02）。[官方範例](https://github.com/inclusionAI/Ming-Image#layer-decomposition-demo) · [官方預覽](https://x.com/TheInclusionAI/status/2125942341903253726)
- **工程推論，論文未驗證**。可將 Ming 的 RGBA 輸出交給 ReDesign 做後續重建。交付前按遮擋順序重組，檢查漏件、重複、透明邊緣與文字差異。若後續會移動部件，先試移動並檢查露出的原遮擋區，再決定需補繪的範圍。
- 0.2 Layer 專屬論文／技術報告、訓練資料、訓練程式與訓練配方為未知／未公開（2026-12-02）。

## 開源與來源

- Hugging Face 公開提供分片 Safetensors 權重，模型授權為 MIT。[模型卡](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer) · [檔案清單](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer/tree/main) · [模型授權](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer/blob/main/LICENSE) · [ModelScope 官方鏡像](https://www.modelscope.cn/models/inclusionAI/Ming-Image-0.2-Design-Layer)
- 官方推論程式亦採 MIT。[GitHub 專案](https://github.com/inclusionAI/Ming-Image) · [程式授權](https://github.com/inclusionAI/Ming-Image/blob/main/LICENSE)
- [0.1 Design-Layer](https://huggingface.co/inclusionAI/Ming-Image-0.1-Design-Layer) 的 Crello 結果適用於 0.1 Layer。[0.2 Design](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design) 的榜單評估的是文生圖。
