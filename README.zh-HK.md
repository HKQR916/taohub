<div align="center">

# TaoHub

**Live TV. Your way.**

自行架設的 Tvheadend 網頁客戶端，將電視直播、電台、錄影、廣播字幕及互動數據放送帶到同一個播放器。

[English](README.md) · **繁體中文（香港）**

[功能特色](#功能特色) · [介面預覽](#介面預覽) · [安裝](#安裝) · [文件](#文件)

</div>

![TaoHub 電視直播及側邊頻道列表](docs/screenshots/01-live-tv.png)

用電腦、手機或平板的瀏覽器連接自己的 Tvheadend，睇直播、聽電台、翻查節目表，或者播放已錄好的節目。TaoHub 亦有獨立的 Android／Android TV 客戶端，方便用遙控器揀台。

TaoHub 是**連接你自己的 Tvheadend 的客戶端**，不提供頻道、訂閱、接收器或廣播串流。截圖中的頻道及節目只用作展示現有配置，並非軟件附送的內容。

## 功能特色

- **電視直播與電台**：按頻道標籤分組、收藏、搜尋、最近收看，以及由 Tvheadend 提供的現正播放／稍後節目資料及節目表。
- **錄影播放**：瀏覽及播放 Tvheadend 錄影，支援由上次位置繼續收看。
- **廣播字幕**：支援日本 ARIB、DVB 點陣字幕及 ATSC 隱藏字幕；實際可用程度取決於來源及已安裝的媒體工具。
- **雙語字幕**：將原有日文 ARIB 或英文 ATSC 文字與譯文一併顯示。Qwen-MT 中國區（包括 Qwen-MT-Flash）可選簡體中文、繁體中文及粵語目標語言。翻譯需要自行設定供應商憑證，並可能產生 API 費用。
- **互動數據放送**：支援部分日本 BML 及香港 MHEG-5，透過畫面的四色鍵、方向鍵、數字、OK 及返回鍵操作；相容程度視乎廣播服務。
- **靈活的播放設定**：H.264／HEVC 輸出、碼率、解像度、幀率、音軌及純聲音模式；可使用 Intel GPU 處理或 CPU 後備。相容的反交錯流程可保留 50／59.94／60 fps 輸出，仍受硬件能力及帳戶上限約束。
- **日常收看更方便**：停滯超過指定時間後自動重連、可選睡眠定時器，以及將目前的 HLS 串流交給本機 VLC 播放。
- **按喜好調整介面**：經典及電視風格主題，中／日／英文字體分別設定、全站預設與個人偏好；內置 Noto、霞鶩文楷及 Liberation 等開放授權字體。
- **多個 Tvheadend 來源**：自訂伺服器名稱、在側邊選單切換來源，並指定使用者可存取的伺服器／頻道。每位觀眾獨立切換，兩邊的頻道不會混在一起。
- **帳戶及權限管理**：管理員／使用者角色、訪客網段，以及頻道、碼率、解像度、幀率及同時播放數目限制。
- **網頁、PWA 與電視客戶端**：瀏覽器收看、可選 HTTPS／PWA 入口，以及支援遙控器操作和頻道標籤篩選的 Android TV 介面。

## 介面預覽

### 想睇甚麼，一眼就找到

按頻道組別瀏覽現正播放的節目，開台後保留側邊頻道列表，或者透過節目表查看稍後安排。

![首頁頻道卡片、標籤、收藏及現正播放節目](docs/screenshots/05-channel-home.png)

### 香港 MHEG-5 數據放送

一邊睇節目，一邊使用廣播提供的互動頁面。以下分別展示 TVB 股價查詢及 TVBar，可用畫面的遙控器操作。

| 股價查詢 | TVBar |
| --- | --- |
| ![MHEG-5 股價查詢頁面](docs/screenshots/03-mheg-stock.png) | ![MHEG-5 TVBar 頁面](docs/screenshots/04-mheg-tvbar.png) |

### 日本 BML 數據放送

日本數據頁面可調整影片顯示範圍，呈現電視台的選單、天氣及其他資訊。接收機地區設定及可選的受控廣播通訊，視乎服務和你的設定而定。

| 日本電視台 | NHK |
| --- | --- |
| ![日本電視台 BML 天氣頁面及縮小的影片範圍](docs/screenshots/06-bml-ntv.png) | ![NHK BML 通訊功能資訊頁面](docs/screenshots/10-bml-nhk.png) |

BML 及 MHEG-5 只實作部分接收機功能，並非經認證的電視接收機替代品。部分網絡服務、跨台操作或廣播應用仍可能無法使用。原生影片全螢幕及外置播放器不會包含網頁的數據放送介面。

### 字幕更易睇

雙語模式將原文與譯文放在一起，可調字體、大小、背景透明度及翻譯字幕位置，亦可一鍵還原預設位置。原有廣播字幕繪製方式仍可另行選用。

![日文原文及粵語翻譯字幕，配有深色背景](docs/screenshots/09-bilingual-captions.png)

<details>
<summary>更多日文字幕示例</summary>

![日文 ARIB 廣播字幕](docs/screenshots/07-arib-captions.png)

![配有深色半透明背景的日文字幕](docs/screenshots/08-arib-background.png)

</details>

### 聽電台，也有風景相伴

電台播放配上攝影背景，旁邊可查看節目時間表。電視頻道亦可切換至純聲音模式。

![電台播放、攝影背景及節目時間表](docs/screenshots/11-radio.png)

### 按環境調整播放方式

調整畫質、音軌、字幕及自動重連時間，或者沿用全站預設。可用的處理模式取決於伺服器及媒體組件。

![播放畫質、自動重連、音軌及字幕設定](docs/screenshots/02-playback-settings.png)

<details>
<summary>可選 AVS 解碼配置示例</summary>

![在具備合適 AVS 解碼器的配置下播放 CCTV-2](docs/screenshots/12-avs-playback.png)

此示例使用具備合適解碼器的媒體配置。AVS+ 需要另行選裝；AVS2 有實驗性 CPU overlay。標準建置不提供 AVS3 或 DRA，而 Intel GPU 輸出編碼亦不代表輸入格式可用硬件解碼。詳見[媒體能力說明](work/mheg-review/source/AVS-DRA.md)。

</details>

## 安裝

### 安裝前準備

你需要一台已設定好頻道、可以連線的 **Tvheadend 伺服器**，以及所需的登入資料。TaoHub 獨立運行，透過 FFmpeg 等媒體工具提供適合瀏覽器播放的串流。

來源安裝腳本支援 Ubuntu 22.04+，以及已安裝 Container Manager／Docker 的 Synology DSM。x86-64 及 ARM64 可用 CPU 模式；Intel 模式需要已開放存取、且受支援的 Intel render 裝置。實時轉碼能力視乎來源、處理器、驅動程式及播放設定。

### Ubuntu／Linux

下載完整 repository，然後進入應用目錄：

```bash
git clone https://github.com/HKQR916/taohub.git
cd taohub/work/mheg-review/source
sudo bash install.sh
```

腳本會偵測 Intel 或 CPU 模式，亦可自行指定：

```bash
sudo bash install.sh --intel
# 沒有受支援的 Intel GPU 時：
sudo bash install.sh --cpu
```

如需內置的可選 AVS+ 解碼器，加上 `--avs-plus`，例如 `sudo bash install.sh --intel --avs-plus`。此選項不會加入 AVS2、AVS3 或 DRA。

首次從來源建置需要下載依賴及編譯媒體工具，請預留時間與磁碟空間。其他 Linux 發行版、完整先決條件及舊安裝升級方法，請參閱[應用 README](work/mheg-review/source/README.md)。

### Synology DSM — 全新安裝

先在 DSM 套件中心安裝 Container Manager（或 Docker），將**完整 repository** 複製或 clone 到 NAS，開啟 SSH 作安裝設定，再於應用目錄執行：

```bash
cd taohub/work/mheg-review/source
sudo bash install-synology.sh
```

具備受支援 Intel render 裝置的 NAS 可用 `--intel`；ARM64 或純 CPU 系統用 `--cpu`，亦可另加 `--avs-plus`。

Synology 腳本只用於**全新安裝**，會拒絕已有的 project／設定。現有 NAS 升級時須保留原有 Compose、overlays 及資料。

### 首次開啟

1. 在私人網絡開啟 `http://<server-address>:8787`。
2. 在 **Connection settings** 填寫 Tvheadend 地址及登入資料。
3. 對外開放前，先設定管理員及存取規則。
4. 選台播放，再按需要調整 **Playback settings**。

安裝程式可偵測已連線的 Tailscale，在符合先決條件時準備可選的 HTTPS／PWA 入口，同時保留 HTTP。直接對外的公網 HTTPS 屬獨立主機設定，標準安裝程式不會自動建立。詳見下方 HTTPS 文件。

## 客戶端與相容性

| 客戶端 | 說明 |
| --- | --- |
| 電腦／手機瀏覽器 | 播放能力視乎瀏覽器的編解碼器及全螢幕支援。 |
| PWA | 安裝需要受信任的 HTTPS 來源及瀏覽器支援。 |
| Android／Android TV | 提供獨立客戶端來源及建置說明，需要連接 TaoHub 伺服器。 |
| VLC | 觀看裝置須先安裝 VLC；電腦直接開啟需要一次性設定協定處理器，亦可下載播放清單或複製連結。 |

Android TV 一般播放仍使用伺服器的播放流程。裝置端原生解碼屬受限制的管理員試驗，並非通用的伺服器轉碼替代方案。支援格式及仍待實體裝置驗證的部分，請參閱客戶端文件。

## 文件

- [應用 README 及版本記錄](work/mheg-review/source/README.md)
- [Android／Android TV 客戶端](work/mheg-review/source/android-client/README.md)
- [VLC／外置播放器設定](work/mheg-review/source/EXTERNAL-PLAYER.md)
- [Tailscale HTTPS／PWA](work/mheg-review/source/TAILSCALE-HTTPS.md)
- [直接公網 HTTPS](work/mheg-review/source/PUBLIC-HTTPS.md)
- [媒體能力及 AVS 限制](work/mheg-review/source/AVS-DRA.md)
- [驗證記錄及已知限制](work/mheg-review/source/VALIDATION.md)
- [開發規則](AGENTS.md) · [公開交接](HANDOFF.md) · [GitHub 同步](GITHUB-SYNC.md)

應用來源、測試及 Docker 建置均位於 `work/mheg-review/source/`，請保留此目錄結構。本介紹以 v0.32.7 來源快照為準；使用者提供的截圖只作示範，不代表所有頻道或裝置均通過相容性認證。

## 鳴謝及授權說明

TaoHub 使用 Tvheadend、FFmpeg、libaribcaption、web-bml、MythTV FreeMHEG、Hls.js、CCExtractor 及其他開源組件。重新散布時須保留各組件的來源及個別授權聲明，詳見 [THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) 及[授權文件](work/mheg-review/source/licenses/)。

截圖由專案擁有人提供並授權用於本介紹；當中的廣播節目、電視台標誌及數據頁面內容仍屬各自權利人，並不適用於應用組件的授權。詳見[截圖說明](docs/screenshots/README.md)。

本頁參考 [KonomiTV README](https://github.com/tsukumijima/KonomiTV) 以功能與畫面介紹軟件的編排方式；文字及截圖均描述 TaoHub，沒有沿用 KonomiTV 的素材或功能宣稱。
