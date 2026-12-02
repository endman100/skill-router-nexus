---
name: sparseread
description: >-
  說明與評估 SparseRead 的免訓練代理人閱讀控制。當大型文件、PDF、日誌、表格或多檔案只需少量可追溯證據，
  要降低代理人推論的 token 用量，或判斷何時採用原生讀取與完整視圖時使用。
---

# SparseRead

SparseRead 是工具型 AI 代理人的閱讀控制層。外部資料進入模型上下文前，先依下一步決策所需的證據選取片段、無損視圖或精確運算結果，降低整份資料在後續模型呼叫中反覆佔用的 token。可沿用原代理人模型與權重，無需重新訓練或另訓練生成式壓縮模型。 [arXiv v3 §1–2](https://arxiv.org/html/2608.22237v3)

正式論文為 **Read Less, Solve More: Token-Efficient Sparse Reading of External Content for AI Agents**（Liu 等人，arXiv:2608.22237v3，2026-11-30）。專案頁沿用 v1 題名 **Read Less, Solve More: Token-Efficient Sparse Reading for AI Agents**。 [arXiv 摘要](https://arxiv.org/abs/2608.22237) · [v1 論文](https://arxiv.org/pdf/2608.22237v1) · [官方專案頁](https://sparseread.pages.dev/)

## 何時使用

- **採用稀疏讀取**　長文件或 PDF 局部問答、跨檔案稽核、日誌定位、逐步查證網頁來源，或大型表格的欄位查詢。每次請求先列出待查事項，保留來源位置及仍缺的證據。
- **採用原生工具或完整視圖**　物件很小、原生工具即可一次完成、模型確實需要全文逐字檢查，或可用 Reader 無法可靠提供證據。需要掃描全表時，可由支援該操作的 Reader 精確運算，只回傳結果、列數與來源。 [論文 v3 §3–4](https://arxiv.org/html/2608.22237v3)

## 架構與推論流程

1. **Read Intent Protocol**　控制層以本次意圖為優先，會話意圖補足缺項。意圖不明或採用 `scout` 時先取得有限的 Object Preview；明確時可直接找證據。統一動作為 `scout`、`focus`、`collect`、`refine`、`verify`。
2. **Adaptive Reader Backends**　證據層用統一介面處理文字／PDF、表格／JSON、多檔集合及腳本庫。定位方式依來源而異，例如詞彙比對、BM25、混合檢索、欄位或鍵路徑。依資料類型、大小與意圖，從達到校準可靠度的配置中選預估成本最低者。
3. **Budgeted Read Gate**　一次閱讀以同一來源版本和目標為範圍，固定可忠實呈現全文且成本最低的完整視圖，長度為 `L` 個字元。送出前核對估計值及序列化後的實際字元數，讓累計稀疏負載 `E ≤ L`。下一批無法完整放入時，改提供完整視圖一次，已提供則重用，並結束該輪閱讀。
4. **EvidencePack**　記錄帶錨點的證據、實際處理範圍、送入上下文的量與各待查事項的覆蓋情形。SHA-256 指紋變更會使該來源的舊紀錄失效。代理人依證據決定補讀、驗證或作答。 [論文 v3 §4、演算法 1、附錄 A](https://arxiv.org/html/2608.22237v3)

論文校準使用獨立標註的開發請求，以 95% Wilson 區間下界估計配置可靠度，門檻 `0.6`，分組少於 20 筆時採該資料類型的預設配置，仍須通過門檻。評測期間只更新成本估計。 [論文 v3 附錄 E](https://arxiv.org/html/2608.22237v3)

## 實驗結果

v3 主評測以 NanoBot 執行六個模型（含 Claude Opus 5、DeepSeek-V4-Flash／Pro、Qwen3.6-Plus、GLM-5.1、Kimi-K2.5）。五個場景為長文閱讀（LooGLE、PinchBench、Workspace-Bench-Lite）、多檔稽核（QwenClawBench）、結構化分析（QwenClawBench、SpreadsheetBench Verified）、網路深度搜尋（FRAMES、BrowseComp-Plus）與科學腳本生成（MDGYM 的 LAMMPS 任務）。原生 Naive 基線保留自行搜尋與部分讀取能力。 [論文 v3 §6.1、附錄 B](https://arxiv.org/html/2608.22237v3)

- **主評測**　總 token 減少 15.7–92.9%，端到端時間減少 23.0–89.0%，中位數各為 61.4%、53.7%。29/30 個模型與場景組合的分數持平或提升，GLM-5.1 的科學場景退步。 [論文 v3 圖 6](https://arxiv.org/html/2608.22237v3)
- **網路深度搜尋**　六個模型的任務分數提高 5–14 個百分點，token 減少 31.0–43.0%，時間減少 23.0–37.0%。BrowseComp-Plus 使用固定語料。 [論文 v3 §6.2、附錄 B](https://arxiv.org/html/2608.22237v3)
- **比較與移植**　與靜態／代理式 RAG、ACON 和保留最近十次觀察的遮罩一起比較的 15 組中，SparseRead 分數均持平或優於 Naive，6 組 token 最少、9 組耗時最少。NanoBot、OpenCode、OpenClaw 的 18 組移植評測，15 組分數持平或提高，另三組下降 0.013–0.031。 [論文 v3 圖 7、表 1](https://arxiv.org/html/2608.22237v3)
- **專案頁的 v1 口徑**　早期 125 項通用任務與科學場景的評測，包含適合原生讀取的對照場景，分數持平或提高為 26/30。LooGLE 長文五問的單次重播由 369,042 降至 50,699 tokens，97.8 秒降至 39.4 秒，兩組同為 1.0 分。 [官方專案頁](https://sparseread.pages.dev/) · [論文 v3 附錄 C](https://arxiv.org/html/2608.22237v3)

## 限制與適用邊界

- 累計內容的 `2L` 上界限於固定來源與視圖的單次閱讀，排除另行設限的預覽和協定中繼資料。計量單位為原始字元，跨輪重送、計費 token 和延遲須各自衡量。覆蓋紀錄與錨點只提供查證線索，證據是否足夠仍由代理人判斷。 [論文 v3 §4、附錄 A](https://arxiv.org/html/2608.22237v3)
- 強制稀疏讀取可能比原生流程更貴。附錄 C 的 SPARQL 對照任務約多用 309% token。科學場景評估 LAMMPS 腳本生成，完整模擬執行及物理驗證超出該場景的評測範圍。 [論文 v3 附錄 B–C](https://arxiv.org/html/2608.22237v3)
- **工程推論，論文未驗證**　導入前可用相同模型、任務與評分對照宿主的原生工具，分開記錄任務分數、端到端耗時與實際費用，確認目標工作負載值得切換。

## 開源、部署與來源

- 官方公開核心程式、適配器和 v0.1.4 原始碼安裝包及校驗值，程式碼採 MIT。論文標示 arXiv 永久非專屬授權。 [官方 GitHub](https://github.com/Liuzedooong/SparseReading) · [MIT LICENSE](https://github.com/Liuzedooong/SparseReading/blob/main/LICENSE) · [v0.1.4 釋出](https://github.com/Liuzedooong/SparseReading/releases/tag/v0.1.4) · [論文 v3](https://arxiv.org/html/2608.22237v3)
- 安裝指南提供 `auto` 與 `advisory`，OpenCode V2 首次全域安裝預設 `advisory`，保留原生工具。適配器含 NanoBot、OpenCode、OpenClaw、Claude Code、Codex CLI 和 Pi。v0.1.4 驗證主要涵蓋指定的 macOS arm64 宿主版本。 [安裝指南](https://github.com/Liuzedooong/SparseReading/blob/main/docs/sparseread_installation.md) · [宿主驗證矩陣](https://github.com/Liuzedooong/SparseReading/blob/main/docs/framework_upgrade_20261114/validation-summary.md)
- **未知／未公開（2026-12-02）**　SparseRead 專屬 Hugging Face 模型權重、模型卡與完整評測資料集未見官方釋出。專案提供部分歷史回放，並列明缺少完整早期矩陣原始表、Opus 5／Kimi-K2.5 軌跡及部分評測素材。Hugging Face 有論文頁，LooGLE 和 FRAMES 各有上游資料集卡。 [專案頁](https://sparseread.pages.dev/) · [Hugging Face 論文頁](https://huggingface.co/papers/2608.22237) · [LooGLE](https://huggingface.co/datasets/bigai-nlco/LooGLE) · [FRAMES](https://huggingface.co/datasets/google/frames-benchmark)
