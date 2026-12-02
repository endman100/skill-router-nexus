---
name: endpoint-distribution-matching-distillation
description: "在設計或比較文生圖 diffusion／flow matching 的少步蒸餾、重現 eDMD 四步學生，或查核公開 LoRA、採樣網格與基準時使用。"
---

# eDMD 終點分布匹配蒸餾

Tong Zhao 等人在預印本 *eDMD: Endpoint Distribution Matching for Few-Step Diffusion Distillation*（arXiv:2611.17194 v2）提出 Endpoint Distribution Matching Distillation（eDMD）。它用學生每次完整去噪交付的最終樣本訓練一個共用的 fake-score 模型（critic），再以同一個 critic 和教師的預測差修正各去噪步。論文用二維樹狀合成分布展示，中間預測的混合分布或逐段狀態可能引入參照殘差，即使最終分布已匹配也會繼續修正學生。[論文 §3–4](https://arxiv.org/html/2611.17194v2#S3)

## 何時使用與適用邊界

- 有可查詢的預訓練文生圖教師與提示詞，目標是把最終出圖壓到少數去噪步時，可評估 eDMD。論文以四步學生驗證，蒸餾過程無須真實訓練圖片。[論文 §5.1](https://arxiv.org/html/2611.17194v2#S5.SS1)
- **工程推論，論文未驗證**。若交付要求逐步重現教師軌跡，終點匹配無法作為中間狀態的驗收依據。若無法重新訓練且目標底模沒有相容的蒸餾權重，或需直接沿用文生圖以外的效果數字，宜選用已在目標情境驗證的方案。
- 比較文生圖的逐段邊際匹配與多教師整合，可查 [StepX-OPD 的 TDM 說明](../stepx-opd/SKILL.md)。若需求是串流影片的 DMD 訓練，可查 [Wave Forcing](../../AI-Inference-and-Optimization/waveforcing/SKILL.md)。

## 方法與訓練管線

1. **學生 rollout**。架構包含凍結教師、少步學生及共用 critic，後兩者由教師初始化。抽提示詞與高斯噪聲，讓當前學生在固定噪聲網格上做確定性 Euler rollout，全程停止梯度，保留各步狀態與最後的乾淨 latent。[論文 §4、演算法 1](https://arxiv.org/html/2611.17194v2#S4)
2. **訓練終點 critic**。只對最終 latent 重新加高斯噪聲，以加權平方誤差訓練 critic 預測乾淨終點。實驗對每次學生更新做五次 critic 更新，每次用新的提示詞與 rollout，學生重用最後一次 rollout。表 A.2 的 critic 噪聲均勻抽自 $[0.02,0.99)$，SNR 權重裁至 $[1,10]$，Qwen 變體僅設上限 5。[論文 §4、附錄 C、F](https://arxiv.org/html/2611.17194v2#A3)
3. **校準並抽取學生查詢**。每個樣本均勻選一步。中間步從該步落點噪聲 $s$ 到 0.99 之下抽查詢噪聲，依教師跨噪聲層級的預測一致性加權。校準會扣除加噪所致的預期平均效應，偏向額外漂移較小的層級。每組教師、引導設定及學生網格在訓練前以教師樣本校準一次。末步均勻抽取 $[0.02,0.99)$。[論文 §4.3、附錄 D](https://arxiv.org/html/2611.17194v2#A4) · [官方設定](https://github.com/Westlake-AGI-Lab/eDMD#training)
4. **生成教師目標並更新學生**。通常用單次引導去噪預測。只在選到末步且查詢噪聲低於末步輸入噪聲時，用 precise teacher（PT）從查詢點做四次教師 Euler 更新到零噪聲。學生用同一查詢上的教師目標減 critic 預測，以學生乾淨預測和教師目標的平均絕對差正規化修正量，梯度只通過選中步的乾淨預測。[論文 §4、附錄 C](https://arxiv.org/html/2611.17194v2#S4)
5. **區分模型設定**。SD3-Medium 與兩個 FLUX.2 模型對中間步的乾淨預測重新加獨立噪聲。Qwen-Image-2.1 對中間步實際落點做前向加噪，教師 CFG 為 1。查詢噪聲不低於末步輸入時用 perturbed-attention guidance（PAG，第 6 個區塊、強度 5），低噪聲 PT 用條件預測。[論文附錄 F](https://arxiv.org/html/2611.17194v2#A6)

實驗以 rank-32、alpha 64 的 LoRA 訓練學生，多數 critic 也用 LoRA，FLUX.2 [klein] 9B 主結果用全參數 critic。SD3-Medium／FLUX.2 用 CDM 的 191,500 條提示詞，在 Ascend NPU 上以全域 batch 16、1024×1024 訓練 2,000 次學生更新，教師 CFG 分別為 7／4。Qwen 將約 19 萬條去重提示詞交由官方 prompt enhancer 改寫，以 1K 多長寬比、全域 batch 16 在 H800 訓練 600 次學生更新。[論文 §5.1、附錄 C、F](https://arxiv.org/html/2611.17194v2#S5.SS1) · [Qwen 提示詞增強模型卡](https://huggingface.co/Qwen/Qwen-Image-2.1-PE-T2I)

## 推論與基準

推論只需對應底模加學生 LoRA，依訓練的 scheduler 網格做四步 Euler 採樣，公開 Diffusers 配方的 guidance scale 為 1。SD3-Medium 傳入原始 sigmas `[1.0, 0.75, 0.5, 0.25]`，scheduler 加靜態位移後的完整網格為 `[1, 0.9, 0.75, 0.5, 0]`。FLUX.2 使用對應解析度的四步預設網格。教師、critic 與 PT 都在訓練階段使用。[模型卡](https://huggingface.co/zttzzt/eDMD) · [SD3 scheduler 實作](https://github.com/Westlake-AGI-Lab/eDMD/blob/main/edmd/models/sd3/schedule.py)

DrawBench-1000 用 200 個提示詞各生成五個種子的圖片。下表是論文表 1–2 的 HPSv3++，學生以預算內原始或 EMA 權重的最高分為準。Qwen 使用改寫提示詞及對應長寬比生成，評分用原提示詞，分數在 Qwen 組內比較。[論文 §5](https://arxiv.org/html/2611.17194v2#S5)

| 教師 | eDMD 四步 | 同組最佳列入排名的四步基線 | 教師原步數與分數 |
| --- | ---: | --- | --- |
| SD3-Medium | 11.171 | D-DMD 10.841 | 28 步，8.554 |
| FLUX.2 [klein] 4B | 12.699 | DMD2 11.337 | 50 步，9.236 |
| FLUX.2 [klein] 9B | 12.431 | D-DMD 11.325 | 50 步，9.785 |
| Qwen-Image-2.1 | 14.691 | DMD2 14.212 | 40 步，13.767 |

表 1 另報前三者的 DPG-Bench 為 85.33、83.41、86.41。FLUX.2 4B 的官方四步模型是未列入排名的參照，DPG 為 85.79。表 3 的 FLUX.2 4B 消融中，改用逐段 critic、停用 PT、改用均勻查詢的 HPSv3++ 分別為 11.095、11.667、12.507，完整方法為 12.699。[論文 §5.2–5.3](https://arxiv.org/html/2611.17194v2#S5) · [官方評估說明](https://github.com/Westlake-AGI-Lab/eDMD/blob/main/eval/README.md)

## 限制與公開資源

- 在精確條件去噪器的假設下，若教師目標可表示為指定目標分布的去噪器，各步各查詢的修正訊號全為零，當且僅當學生終點分布匹配該目標。實驗把 PT 用到所有步與噪聲層級時，FLUX.2 4B 訓練崩潰。附錄 C 的 16 張 NPU 設定下，前三個模型的訓練分別耗時約 4.6、9.8、29.8 小時（不含評估）。四個底模的其他學生採樣步數、非文生圖任務及實際服務延遲基準為未知／未公開（2026-12-02）。[論文 §4](https://arxiv.org/html/2611.17194v2#S4) · [附錄 C](https://arxiv.org/html/2611.17194v2#A3)
- **程式碼**。官方公開訓練、校準、推論及評估實作，採 Apache-2.0。程式庫明列教師、學生權重、提示詞與評分模型各自沿用其授權。[官方 GitHub](https://github.com/Westlake-AGI-Lab/eDMD) · [程式碼授權](https://github.com/Westlake-AGI-Lab/eDMD/blob/main/LICENSE)
- **權重**。官方 Hugging Face 提供三組 Diffusers LoRA。SD3-Medium 採 Stability AI Non-Commercial Research Community License，FLUX.2 4B 採 Apache-2.0，FLUX.2 9B 採 FLUX Non-Commercial License v2.1。Qwen-Image-2.1 蒸餾 LoRA 為未知／未公開（2026-12-02）。[模型卡](https://huggingface.co/zttzzt/eDMD) · [權重授權](https://huggingface.co/zttzzt/eDMD/blob/main/LICENSE.md)
- **資料**。官方倉庫提供 DrawBench 評估提示詞及 Qwen 改寫評估檔，訓練提示詞由 CDM 的 `mixed_200k` 提供，Qwen 訓練改寫由官方流程自行產生。CDM repo 標示 MIT。訓練與評估提示詞的獨立授權、預先產生的 Qwen 改寫訓練集、獨立專案頁及 HF 資料集卡為未知／未公開（2026-12-02）。[官方資料說明](https://github.com/Westlake-AGI-Lab/eDMD#data) · [評估資料](https://github.com/Westlake-AGI-Lab/eDMD/tree/main/datasets/eval) · [CDM 提示詞](https://github.com/byliutao/CDM/blob/main/dataset/mixed_200k/train.txt)

## 來源

- [官方 GitHub 與重現設定](https://github.com/Westlake-AGI-Lab/eDMD) · [arXiv 摘要](https://arxiv.org/abs/2611.17194) · [HTML 全文 v2](https://arxiv.org/html/2611.17194v2)
- [Hugging Face 模型卡](https://huggingface.co/zttzzt/eDMD) · [Hugging Face 論文頁](https://huggingface.co/papers/2611.17194)
