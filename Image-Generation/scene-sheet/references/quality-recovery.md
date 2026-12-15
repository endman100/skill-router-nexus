# Scene Sheet Quality Recovery

1. 先比對原圖、基準及目標格。視角問題優先檢查相機位置、前後關係、門窗和世界座標的光源。細節格優先檢查物件設計、材質及原位置。若基準本身不合格，先更換基準再衍生素材。
2. 只處理未通過的格子。保留所有原圖和該輪接受的基準。如果上一輪的基準僅供引導，沿用 `--generate-b`。首次生成失敗且沒有可編輯檔案時，只指定 `--only` 與原案輸入即可；有檔案時附上該格並指定單一修正。

   ```bash
   python scripts/run_scene_pipeline.py --main left-oblique.png --ref other-original.png \
     --anchor scene-output/B.png --only A --repair-image scene-output/A.png \
     --correction 'Keep the near window behind the camera and reveal the opposite wall.' \
     --outdir repair-A
   ```

3. 在仍符合費用預算時，每格最多兩次針對性修改；仍有差異就記錄。API 失敗可查 `generation.json` 中的 HTTP 狀態。若服務回傳 429，`--retries 1` 可依可用的短暫等待時間重送一次。模型、權限或內容拒絕時保留錯誤紀錄並停止該呼叫。
4. 只有新素材通過目視檢查才在新設定檔替換其路徑。素材路徑可使用絕對路徑或相對於設定檔的路徑。保留原始與修復兩輪的生成紀錄，重新拼版與驗證。

   ```bash
   python scripts/compose_scene_sheet.py updated-config.json reviewed-scene-sheet.png
   python scripts/verify_scene_sheet.py reviewed-scene-sheet.png reviewed-scene-sheet.manifest.json
   ```
