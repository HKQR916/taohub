# TaoHub v0.29.0 · 香港 MHEG-5 驗證

2026-10-30（香港時間），在現有 DTMB-HK、Tvheadend 自訂版及 TaoHub Linux 主機上完成。

## 功能與實播

- 從頻道 MPEG-TS pass 的 PAT／PMT 識別 DSM-CC type B、data broadcast ID `0x0106`，以 PID 1001／component tag 11／carousel ID 1 接收真實廣播。沒有把天氣、新聞或股價改為第三方網頁。
- TVB Plus：紅鍵開啟 TVBar；數字 1 開啟七天天氣預報，2 開啟財經頁；Back 返回，重新按紅鍵可再次開啟。
- 無綫新聞台：正確顯示黃鍵「股票報價」入口；黃鍵開啟查詢、輸入代號、OK 顯示廣播內的股票名稱及報價，藍鍵退出。入口與 TVB Plus 不同。
- 還原 Tvheadend pass 重寫前的 SID／ONID／TSID；否則同一共用 carousel 可能載入錯誤的頻道頁面。這些資料從播放工作階段已保存的連線及單一 mapped service 解析；客戶端不提供 mux URL、service ID 或 carousel PID。
- MHEG-5 使用獨立進程內的 MythTV FreeMHEG／DSM-CC 引擎；中文文字、圖片、計時器、連結及按鍵由廣播應用決定。Qt offscreen 輸出透明 PNG，與原有影片播放分開。

## 瀏覽器及回歸

- Chromium headless 實際收看 TVB Plus：CPU H.264／480p／25 fps 有播放時間及影片尺寸，天氣頁透明圖層疊在持續播放的電視畫面上。
- 桌面 1440×1000：用 TaoHub 原有紅鍵、數字鍵完成 TVBar → 天氣頁；瀏覽器無 JavaScript 錯誤。
- 手機尺寸 390×844：MHEG 圖層保持在播放器內。這是桌面 Chromium 的 viewport 測試，沒有實體 iPhone／Safari 驗證。
- 後端完整 suite：208 項，通過（4 項既有條件式 skip）。後續新增原始 MHEG 身分解析測試及針對受影響模組重跑亦通過。
- 所有現有 Node `.cjs` 測試通過，包括 BML 日期／地區／frame clock、播放器、遙控器周邊及字幕 UI 測試。
- 新增 transport 測試涵蓋分塊輸入、準確 service 綁定、未宣告 PID、BML 與 MHEG 分類、PMT 更新、重複／不完整 TS 與遙控代碼；HTTP 測試確認只有工作階段擁有人且仍有頻道權限才可送 MHEG 按鍵。
- AVS／DRA 的相關後端回歸測試通過。沒有修改其編碼路徑；本次未重新進行所有 codec 的完整解碼實播驗證。

## 來源與部署

引擎的固定來源、授權、修改及建置方法見 [mheg-build/README.md](mheg-build/README.md) 和 `mheg-build/SOURCE.json`。完整對應來源放在映像的 `/usr/local/share/taohub-mheg-source`。

8787 沿用 `compose.system-ffmpeg.yaml` 的現場 FFmpeg overlay。8788 從更新前的原有媒體映像加入 Qt、MHEG 引擎及應用檔案，保留原有 FFmpeg／ARIB 工具；升級 Dockerfile 為 `mheg-build/Dockerfile.upgrade`。一般、CPU 及 system-ffmpeg Dockerfile 均包含完整新部署建置步驟。

更新前的來源、資料卷及映像備份位於 `/root/harbour-tv-backups/mheg5-20261030/`，原映像另有 `taohub-backup:mheg5-before-8787` 和 `taohub-backup:mheg5-before-8788` 標籤。部署結果記錄於同目錄的 `deployment.json`。兩個正式實例已更新並為 running；資料卷中所有既有 JSON 檔案 SHA-256 保持不變，兩個映像的 FFmpeg／FFprobe 檔案亦與更新前相同。

更新後，再在 8787 正式容器內沿用其實際已保存的 Tvheadend 連線進行接收器驗證：TVB Plus 紅鍵及無綫新聞台黃鍵均從 channel/pass 收到並顯示正確應用。8788 保留其另外配置的上游；已驗證新引擎啟動、安裝檔案及原有媒體工具校驗碼，沒有替它改用本地 Tvheadend。

現場測試紀錄及截圖位於 `/root/mheg-engine-research/`；這些廣播畫面／TS 不隨原始碼分發。

## 支援範圍

已驗證這兩台現有的廣播互動內容。沒有宣稱完整 MHEG-5 接收機認證；網絡回傳、付款、跨台調諧、外部串流及永久接收機儲存未實作。原有日本 BML 繼續走 Node／web-bml 路徑。
