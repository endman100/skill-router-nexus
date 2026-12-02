---
name: background-erase-network
description: "查閱與評估 Background Erase Network（BEN、BEN2、BEN3／MHFNet）。用於無提示的圖片或影片去背、前景分割、alpha 遮罩與透明合成，以及選擇本機推論或 BackgroundErase 商業服務。"
---

# Background Erase Network（BEN／BEN2／BEN3）

BEN 是 Prama LLC／BackgroundErase 的前景／背景二分影像分割（DIS）家族。第一代論文為 **BEN: Using Confidence-Guided Matting for Dichotomous Image Segmentation**。BEN3 是第三代產品與模型名稱，對應 Maxwell Meyer、Jack Spruyt 的研究預印本 **MHFNet: Multi-Hypothesis Fusion Network for Dichotomous Image Segmentation**。[BEN 論文](https://arxiv.org/abs/2501.06230) · [MHFNet 論文](https://arxiv.org/abs/2611.38399) · [BEN3 專案頁](https://backgrounderase.com/research/ben3)

## 何時使用

- 商品照、人物或影片的主要前景擷取需要透明 PNG、alpha 遮罩或換背景時，先用 BEN3 公開版檢查代表性素材。需要完整融合版的邊界細化時，可用官方展示或 API 比較同一批素材。
- 文字指定物件或實例分割用 [Xiaomi-Lens](../xiaomi-lens/SKILL.md)。點、框或遮罩提示用 [Segment Anything](../segment-anything/SKILL.md)。海報要還原可編輯文字、圖形與疊放順序時，用 [ReDesign 拆層](../decompose-poster-layers/SKILL.md)。
- 需要移除畫面中的物件並補回遮擋區域時，圖片用 [LensErase](../../Image-and-Design/lenserase/SKILL.md)，影片用 [StreamErase](../../Video-Editing/streamerase/SKILL.md)。若既有工作已接 fal.ai 或 Venice.ai，可查各自的託管去背介面。[fal.ai](../../Image-and-Design/open-design-fal-image-edit/SKILL.md) · [Venice.ai](../../Image-and-Design/open-design-venice-image-edit/SKILL.md)

## 版本、存取與輸入輸出

| 版本 | 方法與存取 | 輸入與輸出 |
| --- | --- | --- |
| BEN | 以 MVANet 為基礎改良 Base，再以 Confidence-Guided Matting（CGM）從 Base 預測建立 trimap，讓後續訓練的 Refiner 修正不確定區域。Base 公開，Base＋Refiner 為商業版。 | 單張圖片 → 灰階遮罩、RGBA 前景。 |
| BEN2 | 延續 BEN，改良 activation，以 DIS5K 和約 22,000 張專有分割圖片訓練。公開 Base 有 PyTorch、ONNX。當時官方也提供完整模型的展示、API。官方研究總覽確認此代沒有獨立論文。 | 支援單張或批次圖片 → RGBA 前景，亦可逐幀處理影片，輸出帶 alpha 的 WebM 或合成 MP4。 |
| BEN3 公開版 | S3OD 衍生的候選生成器與推論程式公開。DINOv3 ViT-B/16 編碼、DPT 式多尺度解碼產生 3 張軟遮罩，由學習式品質頭選最高分。 | 單張或批次 RGB → RGBA 前景、8-bit 單通道 alpha。影片按幀分批 → 透明 VP9 WebM 或純色背景 MP4。 |
| BEN3 完整版 | 加入專有候選融合網路。可透過官方展示、圖像 API、企業 API 或另約的裝置端／自架授權取得。 | 公開的 `/v2` 圖片 API 支援上傳、URL 或 Base64，回傳 RGBA（預設 PNG）、單通道 alpha 或換背景合成圖。影片另有面向部分企業的代管服務。 |

BEN3 公開實作預設以 **1024×1024** 推論，將選中的 sigmoid 遮罩以雙線性插值還原至影像尺寸，再量化至 0–255 作為 alpha。可用 CUDA（預設 FP16）或 CPU（FP32）。`ben3.pth` 含編碼器狀態，推論不另抓骨幹權重。透明 WebM 與音訊合併需要 FFmpeg／ffprobe。[推論原始碼](https://github.com/PramaLLC/BEN3/blob/main/src/ben3/model.py) · [API 文件](https://backgrounderase.com/docs) · [企業影片說明](https://backgrounderase.com/articles/video-background-removal-enterprise)

## MHFNet 論文方法與訓練

1. 先重訓 S3OD 生成器，對遮罩施加邊界加權 BCE、soft IoU 與邊界 Dice 監督，並訓練候選品質頭。凍結生成器後，以 **2048×2048** 產生 3 張軟遮罩，縮至 **1024×1024**，和同尺寸 RGB 串接成 6 通道。
2. 融合器用卷積投影、四階 Swin-Tiny 編碼、跨尺度注意力與粗到細的解碼器預測軟遮罩。候選逐像素平均 ≤0.01 固定為背景，≥0.99 固定為前景，融合器只修改中間區間。門檻應用於訓練與推論。
3. 論文 v1 的融合器以不確定區域 Charbonnier、全域 L1 和多尺度 Laplacian 損失等權訓練。AdamW、學習率 1e−5、100 epochs、8 張 V100、設定 batch size 1，以 DIS-VD 選 checkpoint。專案頁對 Charbonnier 的監督區域有不同表述，重現論文以 v1 §III-D–E 為準。[論文全文](https://arxiv.org/html/2611.38399v1) · [專案頁](https://backgrounderase.com/research/ben3)

## 基準與限制

- **MHFNet 論文配置**（同一重訓 S3OD，比較選一張與融合）。DIS-TE1–4 共 2,000 張，weighted F 由 **0.8915 升至 0.9054**，MAE 由 **0.0277 降至 0.0255**。融合的 max F、S-measure、mean E-measure 為 **0.922、0.923、0.952**（表 I 取三位小數）。這組數字適用於論文的研究管線。[論文](https://arxiv.org/abs/2611.38399)
- **研究 GPU 計時**（RTX 3090、FP16、batch 1、合成張量、未載入任務權重）。選一張 **343.84 ms／2.91 張每秒／4.109 GiB**，整合融合 **398.10 ms／2.51 張每秒／4.304 GiB**。計時範圍為 GPU 管線，排除解碼、主機傳輸與磁碟 I/O。官方首頁另列產品 API 的中位回應時間 **<500 ms**，測試條件未知／未公開（2026-12-02）。[論文 §V-H](https://arxiv.org/html/2611.38399v1) · [官方首頁](https://backgrounderase.com/)
- **早期版本**。BEN Base → Base＋Refiner 在 DIS-VD 的 MAE 為 **0.0309 → 0.0270**、Dice 為 **0.8806 → 0.8989**、IoU 為 **0.8371 → 0.8506**。BEN2 README 提供 DIS5K 驗證集與專有資料的 IoU／Accuracy 比較圖，未逐柱標註精確值。[BEN 論文](https://arxiv.org/abs/2501.06230) · [BEN2 評測圖](https://github.com/PramaLLC/BEN2/blob/main/BEN2_demo_pictures/model_comparison.png)
- 論文以**二元真值**評估 DIS，輸出仍可為軟遮罩。8-bit alpha 可供合成。若驗收要求真實半透明度或逐幀一致性，需用有對應真值或跨幀驗收的流程。論文測試中有 **6.3%** 像素可修正，**0.84%** 的全部像素遭錯誤鎖定，融合器無法修回。[論文](https://arxiv.org/abs/2611.38399)
- **工程推論，論文未驗證**。逐幀輸出應在亮、暗背景上播放，檢查髮絲、薄紗與移動邊緣的閃爍。公開版獨立品質基準、實測圖片延遲／影片 FPS、最低顯存、商業完整版與論文 checkpoint 的精確對應均為未知／未公開（2026-12-02）。

## 程式碼、權重、資料與商用

- **程式碼**。BEN 與 BEN2 官方 GitHub LICENSE 為 MIT。BEN3 README 聲明公開實作採 MIT，仍適用第三方條款。BEN3 商業融合器的原始碼未公開。[BEN LICENSE](https://github.com/PramaLLC/BEN/blob/main/LICENSE) · [BEN2 LICENSE](https://github.com/PramaLLC/BEN2/blob/main/LICENSE) · [BEN3 README](https://github.com/PramaLLC/BEN3#license)
- **權重**。BEN Base 的 HF 標示 Apache-2.0，BEN2 Base 與 BEN3 公開生成器標示 MIT。BEN3 checkpoint 中 Meta 權重的初始化來源未知／未公開（2026-12-02），如含 Meta 發布材料或其衍生物，另核對 DINOv3 使用與再散布條款。各代商業 Refiner／融合器權重未公開下載。[BEN HF](https://huggingface.co/PramaLLC/BEN) · [BEN2 HF](https://huggingface.co/PramaLLC/BEN2) · [BEN3 HF](https://huggingface.co/PramaLLC/BEN3) · [DINOv3 授權](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md)
- **資料**。BEN 論文使用 DIS5K。BEN2 約 22,000 張與 BEN3 約 38,000 張專有訓練影像未隨模型公開。DIS5K 資料集條款限非商業研究／教育，商用資料需原作者同意，另有限制再散布。[DIS5K 條款](https://github.com/xuebinqin/DIS/blob/main/DIS5K-Dataset-Terms-of-Use.pdf) · [BEN2 GitHub](https://github.com/PramaLLC/BEN2) · [BEN3 GitHub](https://github.com/PramaLLC/BEN3)
- **商用**。公開程式及 Base／生成器依各自授權與適用第三方條款。官方允許商用 API／Studio 產出，受服務條款約束。完整模型自架、嵌入、再散布範圍依年度、永久或客製合約，個別報價與合約權利未知／未公開（2026-12-02）。[商用說明](https://backgrounderase.com/help/copyright-and-ai-training/commercial-use) · [服務條款](https://backgrounderase.com/legal/terms) · [模型授權](https://backgrounderase.com/model-licensing)

## 官方入口

- BEN3 [GitHub](https://github.com/PramaLLC/BEN3) · [Hugging Face](https://huggingface.co/PramaLLC/BEN3) · [MHFNet 預印本](https://arxiv.org/abs/2611.38399) · [專案頁](https://backgrounderase.com/research/ben3) · [API 上線公告](https://backgrounderase.com/blog/ben3-is-live)
- 家族與方法沿革 [官方研究總覽](https://backgrounderase.com/research) · [BEN GitHub](https://github.com/PramaLLC/BEN) · [BEN2 GitHub](https://github.com/PramaLLC/BEN2) · [S3OD 論文](https://arxiv.org/abs/2510.21605)
