<div align="center">

# TaoHub

**Live TV. Your way.**

自行架設的 Tvheadend 網頁客戶端，將電視直播、電台、錄影、廣播字幕及互動數據放送帶到同一個播放器。

[English](README.md) · **繁體中文（香港）** · [日本語](README.ja.md)

[功能特色](#功能特色) · [介面預覽](#介面預覽) · [安裝](#下載同安裝) · [文件](#文件)

</div>

### 電視直播

![TaoHub 電視直播及側邊頻道列表](docs/screenshots/01-live-tv.png)

用電腦、手機或平板的瀏覽器連接自己的 Tvheadend，睇直播、聽電台、翻查節目表，或者播放已錄好的節目。TaoHub 亦有獨立的 Android／Android TV 客戶端，方便用遙控器揀台。

TaoHub 是**連接你自己的 Tvheadend 的客戶端**，不提供頻道、訂閱、接收器或廣播串流。截圖中的頻道及節目只用作展示現有配置，並非軟件附送的內容。

## TaoHub 的起點

最初其實只係想：**整一個「畀 Tvheadend 用嘅 KonomiTV」**。

我本身會用 Tvheadend 喺電腦同手機睇電視，但遇到交錯式廣播，唔同播放器嘅效果可以差好遠。我已經唔想再成日研究 VLC 嘅反交錯設定。反而用 KonomiTV 睇日本電視就舒服得多：交畀伺服器嘅 GPU 做反交錯，畫面又順，觀看裝置又唔使煩。

再望返自己部行緊 Tvheadend 嘅 NUC，入面明明有 Intel GPU，點解唔用埋佢？不如由伺服器處理，再送返保留來源動態嘅 50／59.94／60 fps 畫面過嚟。就係咁，慢慢變咗 TaoHub。呢度講緊保留交錯廣播每個場嘅動態，唔係幫原生 30 fps 影片憑空補幀。

我亦想方便啲睇**中國 AVS+ 電視頻道，例如中國嘅 DTMB 廣播**，唔使每部觀看裝置都自己處理解碼。

**TaoHub 即係「Hu Tao's Hub」，胡桃嘅小天地。** 我鍾意胡桃，所以介面都加咗少少佢嘅性格，當然唔少得丘丘謠呢句：

> 大丘丘病了，二丘丘瞧……

特別多謝 [KonomiTV](https://github.com/tsukumijima/KonomiTV) 同開發者帶畀我嘅啟發。TaoHub 係我自己做、以 Tvheadend 為中心嘅獨立專案；胡桃相關元素都係非官方同人致意。

## 功能特色

- **電視直播與電台**：按頻道標籤分組、收藏、搜尋、最近收看，以及由 Tvheadend 提供的現正播放／稍後節目資料及節目表。
- **錄影播放**：搜尋已完成的 Tvheadend 錄影、跳轉播放位置、由上次位置繼續收看，並在權限允許時下載原始檔案。
- **廣播字幕**：支援日本 ARIB、DVB 點陣字幕及 ATSC 隱藏字幕；實際可用程度取決於來源及已安裝的媒體工具。
- **雙語字幕**：將原有日文 ARIB 或英文 ATSC 文字與譯文一併顯示。Qwen-MT 中國區（包括 Qwen-MT-Flash）可選簡體中文、繁體中文及粵語目標語言。翻譯需要自行設定供應商憑證，並可能產生 API 費用。
- **互動數據放送**：支援部分日本 BML 及香港 MHEG-5，透過畫面的四色鍵、方向鍵、數字、OK 及返回鍵操作。日本 BML 亦支援經受控伺服器橋接的連網功能，包括相容的連線檢查及 HTTP(S) 請求；管理員可開啟 **Always Allow**，避免重複確認。相容程度視乎服務；MHEG-5 網絡互動尚未實作。
- **靈活的播放設定**：H.264／HEVC 輸出、碼率、解像度、幀率、音軌及純聲音模式；可使用 Intel GPU 處理或 CPU 後備。相容的反交錯流程可保留 50／59.94／60 fps 輸出，仍受硬件能力及帳戶上限約束。
- **AVS+ 播放**：透過可選的 `--avs-plus` 媒體建置支援，以我接收嘅中山 DTMB 554 MHz 為示例。
- **日常收看更方便**：停滯超過指定時間後自動重連、可選睡眠定時器，以及將目前的 HLS 串流交給本機 VLC 播放。
- **按喜好調整介面**：經典及電視風格主題，中／日／英文字體分別設定、全站預設與個人偏好；內置 Noto、霞鶩文楷及 Liberation 等開放授權字體。
- **多個 Tvheadend 來源**：自訂伺服器名稱、在側邊選單切換來源，並指定使用者可存取的伺服器／頻道。每位觀眾獨立切換，兩邊的頻道不會混在一起。
- **帳戶及權限管理**：管理員／使用者角色、訪客網段，以及頻道、碼率、解像度、幀率及同時播放數目限制。
- **網頁、PWA 與電視客戶端**：瀏覽器收看、可選 HTTPS／PWA 入口，以及支援遙控器操作和頻道標籤篩選的 Android TV 介面。

### 懷舊 CRT 播放器

想要舊式電視嘅感覺？喺外觀設定開啟懷舊 CRT 播放器，就有圓角外框、可選掃描線同綠色台號。顏色、大小、角落同顯示時間都可以調，台名及目前節目可以分別開關，亦可以一鍵重設。設定儲存在你嘅裝置，兩款網站版面都用得；原生影片全屏同 VLC 會用返各自嘅顯示方式。

## 介面預覽

### 想睇甚麼，一眼就找到

按頻道組別瀏覽現正播放的節目，開台後保留側邊頻道列表，或者透過節目表查看稍後安排。

![首頁頻道卡片、標籤、收藏及現正播放節目](docs/screenshots/05-channel-home.png)

### 節目表

按頻道標籤、日期及時間瀏覽節目表，搜尋目前的時間範圍，或者只看收藏頻道；按 **Now** 可返回現時時段。目前節目表一律以香港時間（UTC+8）顯示，海外頻道亦一樣。

![按頻道標籤及時間排列的節目表](docs/screenshots/13-programme-guide.png)

### 錄影列表

**Recordings** 頁面列出 Tvheadend 上已完成的錄影。可按節目或頻道搜尋，查看錄影時間與長度，直接播放，或在權限允許時下載原始檔案。錄影仍存放於 Tvheadend。

![已完成錄影列表、搜尋及原始檔案下載](docs/screenshots/14-recordings.png)

### 錄影管理

我可以直接喺 TaoHub 管理錄影：以管理員登入，揀 **Recordings → Manage recordings**，就可以新增、修改、啟用、停用或取消預約、停止錄影，以及刪除已完成嘅錄影項目／檔案。新增時可以揀頻道同 Recording Profile；Autorec 同 Time Record 亦有獨立設定，可以揀星期、時間同其他規則。規則時間跟 TVH 伺服器時區。

喺 EPG 揀節目後，可以揀錄影一次，或者建立 Autorec。揀 Autorec 會先開設定頁，帶入節目名稱，畀你修改規則後先儲存。每台 TVH 嘅清單分開顯示，訪客同一般用戶沿用原有播放權限。

### 錄影播放

錄影播放器有時間軸、前後跳轉 30 秒及續播功能。跳轉、續播或更改播放設定時，會從選定位置準備新的串流，沿用直播的畫質、音軌、字幕及帳戶上限。亦可交給 VLC 播放；TaoHub 保存的網頁播放位置與 VLC 的進度分開。已登入管理員可以直接喺錄影管理頁預約同刪除錄影。

![錄影播放、時間軸及側邊錄影列表](docs/screenshots/15-recording-player.png)

### 香港 MHEG-5 數據放送

一邊睇節目，一邊使用廣播提供的互動頁面。以下分別展示 TVB 股價查詢及 TVBar，可用畫面的遙控器操作。

#### 股價查詢

一路睇節目，一路用廣播提供嘅頁面查股價。

![MHEG-5 股價查詢頁面](docs/screenshots/03-mheg-stock.png)

#### TVBar

開啟 TVBar，就可以睇天氣、財經同新聞資訊。

![MHEG-5 TVBar 頁面](docs/screenshots/04-mheg-tvbar.png)

### 日本 BML 數據放送及連網功能

日本數據頁面可調整影片顯示範圍，呈現電視台的選單、天氣及其他資訊。接收機地區設定及可選的受控廣播通訊，視乎服務和你的設定而定。

#### 日本電視台：選單同天氣

![日本電視台 BML 天氣頁面及縮小的影片範圍](docs/screenshots/06-bml-ntv.png)

#### NHK：連網功能

喺 Receiver settings 開啟連網，就可以使用相容嘅 BML 線上服務。**Always Allow** 可以省返每次確認請求嘅步驟。

![NHK BML 通訊功能資訊頁面](docs/screenshots/10-bml-nhk.png)

BML 及 MHEG-5 只實作部分接收機功能，並非經認證的電視接收機替代品。部分網絡服務、跨台操作或廣播應用仍可能無法使用。原生影片全螢幕及外置播放器不會包含網頁的數據放送介面。

### 雙語翻譯字幕

雙語模式（Bilingual）會按所選字幕軌自動判斷來源：ARIB 係日文，ATSC CC 係英文；翻譯目標保留你原本設定。兩者共用同一套翻譯字幕外觀設定，將原文與譯文放在一起，可調字體、大小、背景透明度及翻譯字幕位置，亦可一鍵還原預設位置。原有廣播字幕繪製方式仍可另行選用。

![日文原文及粵語翻譯字幕，配有深色背景](docs/screenshots/09-bilingual-captions.png)

#### 原有日文字幕

鍾意原本嘅顯示方式，可以保留 ARIB 廣播字幕。

![日文 ARIB 廣播字幕](docs/screenshots/07-arib-captions.png)

#### 日文字幕背景

加返深色半透明背景，睇字幕會輕鬆啲。

![配有深色半透明背景的日文字幕](docs/screenshots/08-arib-background.png)

### ATSC／北美電視

我亦會用 TaoHub 睇北美電視。Tvheadend 收到嘅 CITY HD、NBC 等頻道，都可以同其他台一樣喺呢個介面播。接收廣播由 Tvheadend 負責，TaoHub 就處理瀏覽器播放。

#### CITY HD

![CITY HD 直播，畫面顯示多倫多](docs/screenshots/17-atsc-live.png)

#### NBC

![喺 TaoHub 播放 NBC](docs/screenshots/19-atsc-nbc.png)

#### 原有英文 Closed Captions

內置 CCExtractor 支援 **CEA-608／CEA-708 隱藏字幕**。去 **Playback settings → Subtitles** 揀 CC 字幕軌或 708 service，亦可以按 **Detect tracks** 搵有內容嘅服務。來源串流本身要保留字幕資料；冇資料嘅台就唔會無中生有。

![CITY HD 英文隱藏字幕](docs/screenshots/16-atsc-closed-captions.png)

#### ATSC 字幕翻譯

設定好翻譯供應商之後，我可以一齊睇英文原文同中文或粵語翻譯。呢個功能係翻譯現有字幕文字，唔係聽聲辨識或者自動抄稿；仍然需要自己嘅 API 憑證，亦會受用量上限同供應商收費影響。

![英文隱藏字幕及中文翻譯](docs/screenshots/18-atsc-bilingual.png)

#### Closed Caption 設定

喺側邊選單開 **Closed captions**，就可以調整 CEA-608／CEA-708 字幕外觀。管理員保存後，全台伺服器嘅使用者都會用同一組設定：

- 跟廣播原本嘅位置，或者選 **Bottom centre** 放喺底部中間。
- 揀等寬、無襯線或襯線字體，文字大小由 75% 到 200%。
- 文字顏色跟廣播，或者自己揀，背景顏色亦可以設定。
- 背景透明度由全透明到實色都得；字與字之間嘅空格會保留背景，唔會每個字中間穿窿。
- 文字邊緣可以唔加效果、加陰影或者描邊，下面即時有預覽。

![全站 CEA-608／CEA-708 字幕設定](docs/screenshots/20-closed-caption-settings.png)

呢組係全站 CC 設定，唔會改到 ARIB／DVB 字幕嘅外觀。用原生影片全螢幕時，裝置可能會改用自己嘅字幕偏好。

### 聽電台，也有風景相伴

電台播放配上攝影背景，旁邊可查看節目時間表。電視頻道亦可切換至純聲音模式。

電台同載入畫面嘅大部分照片，都係我喺**多倫多——我住嘅城市（Toronto, where I live）**影嘅，主要喺 City of Toronto、**416／647** 區域。想你聽電台或者等開台嗰陣，都可以睇吓我呢邊嘅日常風景。

![電台播放、攝影背景及節目時間表](docs/screenshots/11-radio.png)

### 按環境調整播放方式

調整畫質、音軌、字幕及自動重連時間，或者沿用全站預設。可用的處理模式取決於伺服器及媒體組件。

![播放畫質、自動重連、音軌及字幕設定](docs/screenshots/02-playback-settings.png)

### AVS+ 播放 — 中山 DTMB

![在具備合適 AVS 解碼器的配置下播放 CCTV-2](docs/screenshots/12-avs-playback.png)

**已支援 AVS+ 播放**，安裝時選用 `--avs-plus` 媒體建置即可加入解碼器。上圖以我接收嘅**中山 DTMB 554 MHz** 為例，屬我平時使用嘅播放示範。AVS+ 輸入由可選軟件解碼器處理，仍可配合相容 Intel GPU 進行輸出處理／編碼。AVS2 有獨立的實驗性 CPU overlay；標準建置不提供 AVS3 或 DRA，GPU 編碼亦不代表輸入格式可用硬件解碼。詳見[媒體能力說明](work/mheg-review/source/AVS-DRA.md)。

## 下載同安裝

我已經將**來源安裝包**放喺 [GitHub Releases](https://github.com/HKQR916/taohub/releases/latest)。Ubuntu 同 Synology 用同一個包，唔使先 clone 成個 repository。應用、字體、背景相、解碼器來源同授權文件都包埋；Docker 映像會喺你部伺服器上建置，所以第一次安裝要上網下載依賴，同埋預留時間及磁碟空間。

你仍然需要自己一台已設定好嘅 **Tvheadend 伺服器**。SSH 入你想裝 TaoHub 嗰部機，先去到想保存安裝目錄嘅資料夾，再貼下面條指令。下載腳本需要 Bash、curl、tar 同 sha256sum，會先用 Release 腳本內置嘅 SHA256 核對壓縮包，通過先解壓。

### Ubuntu 22.04+

一條指令就可以下載同開始安裝：

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform ubuntu --avs-plus
```

### Synology DSM

先喺 DSM 套件中心裝好 **Container Manager**（或 Docker），開啟 SSH，再喺想保存 TaoHub 嘅資料夾執行：

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform synology --avs-plus
```

兩條指令都已加埋 **AVS+ 支援**，會自動選 Intel GPU 或 CPU 模式。想自己指定就加 `--intel` 或 `--cpu`。支援 x86-64／ARM64，但硬件加速同實時轉碼能力要睇返部機。如果已經係 root，就唔使加 `sudo`。

預設解壓去目前資料夾下面嘅 `./harbour-tv`；想換位置可加 `--directory /path/to/harbour-tv`，上層資料夾要已經存在。只想下載、校驗同解壓，可以加 `--download-only`，唔會開始安裝。

下載腳本唔會覆蓋已有目錄。舊安裝升級請保留原本設定、Compose、overlays 同資料，跟[升級說明](work/mheg-review/source/README.md)做，唔好用新裝指令蓋過現有環境。

想先解壓再自己裝？喺上面其中一條指令加 `--download-only`，就會下載同校驗最新版，唔會開始安裝。之後 `cd harbour-tv`，Ubuntu 用 `sudo bash install.sh --avs-plus`；全新 Synology 安裝用 `sudo bash install-synology.sh --avs-plus`。亦可以直接喺最新 Release 揀版本壓縮包同 SHA256SUMS。壓縮包嘅應用放喺 `harbour-tv/`；Git repository 入面先係 `work/mheg-review/source/`。

### 第一次開啟

1. 喺私人網絡開啟 `http://<server-address>:8787`。
2. 去 **Connection settings** 填 Tvheadend 地址同登入資料。
3. 對外開放之前，先設定管理員同存取規則。
4. 揀台播放，有需要再調 **Playback settings**。

如果已有連線正常嘅 Tailscale，符合條件時亦可加 HTTPS／PWA 入口，同時保留 HTTP。直接公網 HTTPS 有獨立設定方法，見下面文件。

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

應用來源、測試及 Docker 建置均位於 `work/mheg-review/source/`，請保留此目錄結構。本介紹以 v0.32.11 來源快照為準；截圖係我嘅使用示範，不代表所有頻道或裝置均通過相容性認證。

## 鳴謝及授權說明

TaoHub 使用 Tvheadend、FFmpeg、libaribcaption、web-bml、MythTV FreeMHEG、Hls.js、CCExtractor 及其他開源組件。重新散布時須保留各組件的來源及個別授權聲明，詳見 [THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) 及[授權文件](work/mheg-review/source/licenses/)。

呢啲截圖都係我自己使用時影低嘅；當中的廣播節目、電視台標誌及數據頁面內容仍屬各自權利人，並不適用於應用組件的授權。詳見[截圖說明](docs/screenshots/README.md)。

本頁參考 [KonomiTV README](https://github.com/tsukumijima/KonomiTV) 以功能與畫面介紹軟件的編排方式；文字及截圖均描述 TaoHub，沒有沿用 KonomiTV 的素材或功能宣稱。
