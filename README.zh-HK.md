<div align="center">

# TaoHub

**爾乃世之光**

哎呀呀，歡迎光臨～唔使驚，今次真係正經陪你睇電視！呢度係畀你自己架設嘅 Tvheadend 網頁客戶端，將電視直播、電台、錄影、廣播字幕同互動數據放送統統收埋落同一個播放器入面，等你隨時開台都咁順手。

[English](README.md) · **繁體中文（香港）** · [日本語](README.ja.md)

[功能特色](#功能特色) · [介面預覽](#介面預覽) · [安裝](#下載同安裝) · [文件](#文件)

</div>

### 電視直播

![TaoHub 電視直播及側邊頻道列表](docs/screenshots/01-live-tv.png)

只要喺你部電腦、手機或者平板開瀏覽器，連返自己屋企部 Tvheadend，你想睇直播、聽電台、翻節目表定重溫錄影都一樣得！如果想攤喺梳化用遙控器撳台，TaoHub 仲有獨立嘅 Android／Android TV 客戶端等你用。

不過開播之前提提你先：TaoHub 只係**幫你連接自己部 Tvheadend 嘅客戶端**，本身唔會送任何頻道、訂閱、接收器或者串流㗎！截圖入面睇到嘅台同節目純粹係示範現有設定，唔係跟軟件附送㗎～

## TaoHub 的起點

你有冇試過心諗：「如果 Tvheadend 都可以好似 KonomiTV 咁好睇好用就好啦！」呢個小小嘅念頭，就係呢度開張嘅起點喇～

平時你用 Tvheadend 喺電腦或者手機睇交錯式廣播（Interlaced）嘅時候，係咪成日要逐個播放器試反交錯設定，試到個人都燥埋？用 KonomiTV 睇日本台就舒服得多，因為伺服器入面粒 GPU 幫手搞掂晒反交錯，你部電話只要輕鬆收靚畫面就得。

望望自己部行緊 Tvheadend 嘅 NUC，入面粒 Intel GPU 明明坐喺度食花生——唔通唔使佢做嘢咩？！不如由伺服器出馬反交錯，直接送返保留原本場動態嘅 50／59.94／60 fps 順滑畫面去你部機！記住呀，呢度講緊保留交錯廣播本來就有嘅動態，唔係幫原生 30 fps 影片夾硬補幀㗎。

仲有呀，如果你想喺日日帶出街嘅手機、電腦度順順利利睇埋**中國 AVS+ 電視台（好似中國 DTMB 廣播咁）**，唔想部部機自己裝古怪解碼器，咁呢度一樣幫到你手！

呢度要特別多謝 [KonomiTV](https://github.com/tsukumijima/KonomiTV) 同各位開發者帶嚟嘅靈感！TaoHub 係一個專注於 Tvheadend 嘅獨立專案，最緊要你睇得開心～

## 功能特色

- **電視直播同電台，你想睇邊台就邊台**：按頻道標籤分組、加收藏、快速搜尋、翻睇最近收看紀錄，仲有 Tvheadend 即時同下一套節目資料加完整節目表。
- **錄影同即時錄製都咁就手**：唔止可以搜尋已完成嘅錄影、隨便拖時間軸跳轉同記憶續播、喺權限允許時下載原檔；睇緊直播嗰陣你仲可以直接撳「即時錄影」或者錄低目前節目，好似多咗隻隨身錄影機咁！
- **廣播原味字幕**：日本 ARIB、DVB 點陣字幕同 ATSC 隱藏字幕都可以直接疊上畫面；至於邊啲用得，就要睇返你條訊號源同裝咗邊套媒體工具。
- **雙語翻譯字幕**：將日文 ARIB 或者英文 ATSC 原文同譯文一齊擺出嚟畀你睇！配合 Qwen-MT 中國區（包括 Qwen-MT-Flash），簡體中文、繁體中文同地道粵語任你揀。翻譯需要入你自己的 API 憑證，供應商嗰邊可能會計費㗎。
- **互動數據放送，一路睇一路撳**：日本 BML 同香港 MHEG-5 部分功能都搬咗上網頁，畫面隔離就有四色鍵、方向鍵、數字、OK 同返回鍵畀你慢慢玩！日本 BML 仲可以經受控伺服器橋接上網，應對指定連線檢查同 HTTP(S) 請求；如果你係管理員，開埋 **Always Allow** 就唔使成日彈出嚟問你同唔同意喇～相容程度視乎各台服務，MHEG-5 網絡互動暫時未實作。
- **播放設定由你話事**：H.264／HEVC 輸出、碼率、解像度、幀率、換音軌定轉純聲音聽歌／聽新聞都得；有 Intel GPU 就用 GPU 加速，冇嘅就自動退返 CPU 頂上。相容嘅反交錯路線會保留 50／59.94／60 fps 順暢度，當然仍要睇硬件同帳戶上限。
- **AVS+ 播放**：裝機時揀埋可選嘅 `--avs-plus` 媒體建置就睇到——就好似用中山 DTMB 廣播示範嘅畫面咁順！
- **貼心日常小機關**：畫面停咗超過你設嘅時間就會幫你自動重連、夜晚睇電視仲可以開睡眠定時器；想交畀本機 VLC 播，直播同錄影預設直出**原始 TS（全部軌道、唔轉碼、免等轉碼即開即播）**，想轉去轉碼 HLS 亦都可以喺設定一撳切換！
- **扮靚你個播放器**：經典同電視風格兩種主題隨你轉，中／日／英文字體可以分開揀，管理員設好全站預設之後你仲可以留低自己嘅個人偏好；入面預載埋 Noto、霞鶩文楷同 Liberation 等開放授權字體。
- **多台 Tvheadend 隨心切換**：幫每部後端改個易認嘅名，喺側邊欄一撳就轉台切換，管理員亦可以分別授權每位用戶睇邊部伺服器、邊啲頻道。大家各切換各嘅，兩邊台表絕對唔會撈亂！
- **帳戶同權限睇得實**：管理員／一般用戶分工清楚，可設受信任訪客網段，邊個睇得邊個台、最高幾多碼率、解像度、幀率同同時開幾多條流都管得到。
- **網頁、PWA 同電視大芒通殺**：電腦手機瀏覽器開即睇、可選裝 HTTPS／PWA 放上主畫面，仲有專為遙控器同標籤篩選而設嘅 Android TV 介面。

### 懷舊 CRT 播放器

突然想念細個部大牛龜電視機？快啲去外觀設定開返懷舊 CRT 播放器啦！即刻幫你套上圓角電視框、可選掃描線，仲有粒經典綠色台號喺角落頭閃呀閃。顏色、大小、擺邊隻角定自動收埋時間全部任你校，想唔想顯示台名同現正節目都由你決定，玩厭咗隨時一鍵重設！呢組設定會乖乖儲喺你部機入面，兩款網站版面都適用（當然原生影片全屏同 VLC 就會保留佢哋原本嘅畫面啦）。

## 介面預覽

### 想睇咩節目，一眼就捉到

按頻道分組慢慢碌、即刻睇到而家播緊乜，開台之後仲可以留低隔離張頻道表隨時轉台，或者直接掀開節目表睇定陣間有咩好戲。

![首頁頻道卡片、標籤、收藏及現正播放節目](docs/screenshots/05-channel-home.png)

### 節目表

想搵節目唔使估估吓！按頻道標籤、日期同時段篩選節目表，喺當前時間格仔即時搜尋，或者淨係睇你收藏咗嘅頻道；撳一嘢 **Now** 就即刻飛返去而家呢刻。提提你，目前無論本地定海外台，節目表都會統一用香港時間（UTC+8）顯示。

![按頻道標籤及時間排列的節目表](docs/screenshots/13-programme-guide.png)

### 錄影列表

入到 **Recordings**，你會見到跟 Tvheadend 分門別類排好晒嘅分頁，一打開就係你嘅已完成錄影庫！按節目名或者台名搜尋、睇返錄影時間同長度，想即刻播或者喺權限允許下下載原檔都係一下掣嘅事。所有錄影檔案都會穩穩陣陣繼續擺喺你部 Tvheadend 上面。

![已完成錄影列表、搜尋及原始檔案下載](docs/screenshots/14-recordings.png)

### 錄影管理

你直頭唔使離開 TaoHub 就可以打理晒所有錄影！以管理員身分登入之後，睇緊直播嗰陣隨手撳下「即時錄影」（會跟住你喺 **Recording settings** 校好嘅預設時長，出廠預設 30 分鐘）或者「錄製節目」即刻幫你開錄，仲會自動檢查有冇撞期或重複；想詳細執一執預約，就入 **Recordings** 新增、修改、開關、取消、煞停錄影，或者刪走已完成項目同檔案！Recording Profile、頻道、Autorec 同 Time Record 嘅星期時段都可以分開慢慢校（跟返 TVH 伺服器時區）。

喺節目表（EPG）見到心水節目，揀 **Record once**（錄一次）定 **Create Autorec…**（自動追錄）都得——揀 Autorec 會先帶你入設定畫面，預先幫你填好完全比對嘅劇名關鍵字，等你改啱心水先儲存！每部 TVH 嘅錄影清單分開管理，一般用戶同訪客依然只保留原本嘅播放權限。

### 錄影播放

錄影播放器一樣幫你準備好時間軸、快進／倒退 30 秒掣同記憶續播！你每次拉進度條、由上次停低嗰度繼續睇，定轉畫質音效，TaoHub 都會由你揀中嗰一秒重新開一條流，沿用晒直播嘅畫質、音軌、字幕同帳戶上限。想交畀 VLC 播亦冇問題——只係記住你網頁端儲存低嘅進度同 VLC 自己嘅播放位置係分開計㗎。已登入管理員仲可以喺錄影頁直接幫你預約同清位！

![錄影播放、時間軸及側邊錄影列表](docs/screenshots/15-recording-player.png)

### 香港 MHEG-5 數據放送

一路睇節目，一路用廣播送過嚟嘅互動頁面——下面有 TVB 股價查詢同 TVBar 做示範，用畫面個小遙控就可以輕鬆撳到！

#### 股價查詢

劇集廣告時段或者睇新聞嗰陣，順手查埋股價都仲得！

![MHEG-5 股價查詢頁面](docs/screenshots/03-mheg-stock.png)

#### TVBar

打開 TVBar，天氣、財經同新聞資訊一次過睇齊。

![MHEG-5 TVBar 頁面](docs/screenshots/04-mheg-tvbar.png)

### 日本 BML 數據放送及連網功能

睇日本台嗰陣，BML 頁面會幫你將電視畫面縮靚位擺埋一角，騰出空間顯示電視台選單、天氣同節目詳情。至於接收機地區設定同可選嘅受控連網功能點樣運作，就視乎各個電視台同你嘅設定喇。

#### 選單同天氣

![日本電視台 BML 天氣頁面及縮小的影片範圍](docs/screenshots/06-bml-ntv.png)

#### 連網功能

去 Receiver settings 開啟連網之後，你就可以試用相容嘅 BML 線上服務。覺得成日問授權太煩？管理員開返 **Always Allow** 就乾手淨腳啦！

![NHK BML 通訊功能資訊頁面](docs/screenshots/10-bml-nhk.png)

要提多句呀：BML 同 MHEG-5 只係部分實作，唔係攞過官方認證嘅電視接收器，所以個別網絡功能、跨台跳轉或者廣播應用依然可能開唔到；用原生影片全螢幕或者外置播放器時，亦唔會見到網頁嗰層數據放送介面。

### 雙語翻譯字幕

開咗雙語模式（Bilingual）之後，TaoHub 會幫你自動認出字幕軌道原語言——ARIB 就係日文、ATSC CC 就係英文，跟住照你揀好嘅目標語言將原文同譯文並排顯示出嚟！字體、大細、背景透明度同翻譯字幕位置全部可以由你微調，仲可以一鍵還原預設位。如果想保留原本廣播點樣畫就點樣畫，亦可以分開切換返去。

![日文原文及粵語翻譯字幕，配有深色背景](docs/screenshots/09-bilingual-captions.png)

#### 原有日文字幕

想要原汁原味睇日文 ARIB 廣播字幕？保持原文完全唔翻譯一樣咁正！

![日文 ARIB 廣播字幕](docs/screenshots/07-arib-captions.png)

#### 日文字幕背景

遇到白色畫面驚睇唔清？加返層深色半透明底色，字字都即刻醒目晒！

![配有深色半透明背景的日文字幕](docs/screenshots/08-arib-background.png)

### ATSC／北美電視

喺多倫多生活，點少得支援埋北美 ATSC 廣播同 Closed Captions 呢？所以只要你部 Tvheadend 收得到 CITY HD、NBC 呢類頻道，一樣可以搬埋入同一個介面睇！訊號交畀 Tvheadend 接收，瀏覽器流暢播放就放心交畀 TaoHub 幫你處理。

#### CITY HD

![CITY HD 直播，畫面顯示多倫多](docs/screenshots/17-atsc-live.png)

#### NBC

![喺 TaoHub 播放 NBC](docs/screenshots/19-atsc-nbc.png)

#### 原有英文 Closed Captions

TaoHub 內置埋 CCExtractor 引擎，幫你解開串流入面藏住嘅 **CEA-608／CEA-708 隱藏字幕**！去 **Playback settings → Subtitles** 揀 CC 軌或者 708 service，唔肯定邊條先有字就撳吓 **Detect tracks** 幫你搵出嚟。前提係條台本來有送字幕資料呀，如果個台本身乜都冇，TaoHub 都變唔出嚟㗎～

![CITY HD 英文隱藏字幕](docs/screenshots/16-atsc-closed-captions.png)

#### ATSC 字幕翻譯

只要入好自己嘅翻譯供應商設定，你睇北美台都可以同步開埋英文原文加中文或者粵語翻譯！佢係靠翻譯現有字幕文字做雙語，唔係開咪聽聲抄稿㗎；所以一樣要用到你自己嘅 API 憑證，亦會跟供應商嘅用量上限同收費規則。

![英文隱藏字幕及中文翻譯](docs/screenshots/18-atsc-bilingual.png)

#### Closed Caption 設定

喺側邊欄打開 **Closed captions**，你可以親手幫 CEA-608／CEA-708 字幕執靚個樣！管理員一儲存，全站伺服器嘅觀眾都會跟住套靚設定：

- 跟隨廣播原本擺位，或者選 **Bottom centre** 整齊擺喺底中間。
- 揀等寬、無襯線定襯線字體，大細由 75% 到 200% 隨你放大縮細。
- 沿用廣播原本色水，定自己揀文字色同背景色都得。
- 背景透明度由全透到實色任意校——連字同字之間嘅空格位都會幫你補返底色，成個字幕框連貫唔會甩開！
- 想唔加邊、加陰影定描邊？下面仲有即時預覽等你一邊校一邊睇。

![全站 CEA-608／CEA-708 字幕設定](docs/screenshots/20-closed-caption-settings.png)

記住呢組係獨立嘅 CC 全站設定，唔會影響你原本睇開嘅 ARIB／DVB 字幕樣貌；如果轉咗裝置原生全螢幕，電話／電腦有時會改用系統自己預設嘅字幕樣式。

### 聽電台，也有風景相伴

就算唔睇畫面淨係開電台（或者將任何電視台轉做純聲音模式！），畫面隔離依然留有節目時間表，仲會配上地道攝影風景陪住你。

入面擺畀你睇嘅大部分電台同載入畫面相片，都係喺**多倫多——即係 416／647 市區範圍**影嘅日常風景。記住唔係講緊萬錦（Markham）嗰邊嘅 GTA 呀！萬錦係約克區（York Region），從來都唔係多倫多——次次聽到人話「Toronto」點知原來係講緊 **905** 區真係會一頭霧水㗎，嘿嘿！就等你聽電台或者等開台嗰陣，望吓真正嘅多倫多街景啦～

![電台播放、攝影背景及節目時間表](docs/screenshots/11-radio.png)

### 按環境調整播放方式

出街想省流量、返屋企想睇清啲？畫質、音軌、字幕同自動重連秒數隨時都可以由你自己改，或者直接沿用全站預設；開到邊款處理模式就要睇返你部伺服器同媒體組件。

![播放畫質、自動重連、音軌及字幕設定](docs/screenshots/02-playback-settings.png)

### AVS+ 播放（實驗性）

![在具備合適 AVS 解碼器的配置下播放 CCTV-2](docs/screenshots/12-avs-playback.png)

**沒錯，AVS+ 頻道你都可以照樣喺度睇！** 裝機嗰陣選用可選嘅 `--avs-plus` 媒體建置，就可以解碼 AVS+ 廣播（上面張 CCTV-2 截圖就係採用實際嘅**中山 DTMB** 廣播訊號源做示範！）。AVS+ 輸入由可選軟件解碼器負責，相容嘅 Intel GPU 依然可以接手做輸出處理／編碼。另外仲有獨立嘅實驗性 AVS2 CPU overlay；至於標準建置就唔提供 AVS3 同 DRA，有 GPU 編碼亦唔代表呢啲輸入格式可以用硬件解碼。想睇清所有細節，可以望下[媒體能力說明](work/mheg-review/source/AVS-DRA.md)。

## 下載同安裝

係咪心郁郁想自己起返個胡桃電視角落呢？我已經幫你準備好一體化嘅**來源安裝包**擺喺 [GitHub Releases](https://github.com/HKQR916/taohub/releases/latest)！Ubuntu 同 Synology 共用同一個包，你完全唔使 clone 成個 repository 落嚟。應用、字體、背景風景相、解碼器來源同授權文件全部執齊晒入去；因為 Docker 映像會喺你部機本地建置，首次安裝記得保持上網、預返足夠硬碟空間同少少耐性呀～

動手之前，確保你自己已經有一台運作緊嘅 **Tvheadend 伺服器**。之後用 SSH 連入想裝 TaoHub 嗰部機，去到你想放個資料夾嘅位置，揀返你個平台貼一條指令落去就搞掂！下載腳本只需要系統有 Bash、`curl`、`tar` 同 `sha256sum`，佢會先用腳本入面固定好嘅 SHA256 校對一次，確認無誤先至同你解壓㗎。

### Ubuntu 22.04+

抄低下面呢條指令貼落終端機就開工得喇：

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform ubuntu --avs-plus
```

### Synology DSM

先喺 DSM 套件中心裝好 **Container Manager**（或者 Docker），開返 SSH，再去到你想放 TaoHub 嘅資料夾貼落去行：

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform synology --avs-plus
```

兩條指令都幫你開埋 **AVS+ 支援**，而且會自動偵測你部機適合用 Intel GPU 定 CPU 模式。想自己指定邊款？加返 `--intel` 或者 `--cpu` 就得。x86-64 同 ARM64 架構都支援，不過硬件加速同實時轉碼夠唔夠力就要睇返你部機本身規格啦；如果你本身已經係 `root`，仲可以省埋前面個 `sudo`。

安裝腳本預設會將檔案解壓去 `./harbour-tv`。想換第個新資料夾？加返 `--directory /path/to/harbour-tv`（記得上層資料夾要預先起好呀）。放心，下載腳本見到已有目錄就會主動停手唔會亂蓋——如果你已經運行緊舊版想升級，千祈唔好用全新安裝指令蓋上去，記住保留原本設定、Compose、overlays 同資料，跟足[升級說明](work/mheg-review/source/README.md)去升就穩陣晒！

想先拆包望兩眼、遲下先正式動手裝？喺上面任意一條指令後面加個 `--download-only`，佢就會幫你下載、驗證同解壓最新版，但唔會啟動安裝程式。之後你隨時入去 `cd harbour-tv`，Ubuntu 行 `sudo bash install.sh --avs-plus`，全新 Synology 就行 `sudo bash install-synology.sh --avs-plus`；或者你都可以直接喺最新 Release 自己揀版本壓縮包同 `SHA256SUMS`。解壓出嚟應用會直接放喺 `harbour-tv/` 裡面，而呢邊 Git repository 就擺喺 `work/mheg-review/source/`。

### 第一次開啟

1. 喺你嘅私人網絡開瀏覽器入 `http://<server-address>:8787`。
2. 去 **Connection settings** 入返你部 Tvheadend 嘅地址同登入帳號密碼。
3. 打算對外開放之前，記住先設好管理員帳戶同存取規則呀！
4. 跟住就可以揀台開播，有需要再去 **Playback settings** 調校到最啱自己睇～

如果你已經駁好 Tailscale，只要節點符合要求，仲可以開埋可選嘅 HTTPS／PWA 入口，原本嘅 HTTP 照舊用得；如果想直接設定公網 HTTPS，下面份專用文件都寫好晒畀你參考。

## 客戶端與相容性

| 客戶端 | 說明 |
| --- | --- |
| 電腦／手機瀏覽器 | 播放能力視乎瀏覽器的編解碼器及全螢幕支援。 |
| PWA | 安裝需要受信任的 HTTPS 來源及瀏覽器支援。 |
| Android／Android TV | 提供獨立客戶端來源及建置說明，需要連接 TaoHub 伺服器。 |
| VLC | 觀看裝置須先安裝 VLC；電腦直接開啟需要一次性設定協定處理器，亦可下載播放清單或複製連結。 |

順手提一嘴：一般 Android TV 播放一樣行緊伺服器幫你轉碼嗰條流程；裝置端原生解碼目前只係受限制嘅管理員試驗功能，未係通用嘅伺服器轉碼替代品。想睇邊啲格式支援、邊啲仲等緊實機驗證，去 Android 客戶端文件望望就最清楚。

## 文件

- [應用 README 及版本記錄](work/mheg-review/source/README.md)
- [Android／Android TV 客戶端](work/mheg-review/source/android-client/README.md)
- [VLC／外置播放器設定](work/mheg-review/source/EXTERNAL-PLAYER.md)
- [Tailscale HTTPS／PWA](work/mheg-review/source/TAILSCALE-HTTPS.md)
- [直接公網 HTTPS](work/mheg-review/source/PUBLIC-HTTPS.md)
- [媒體能力及 AVS 限制](work/mheg-review/source/AVS-DRA.md)
- [驗證記錄及已知限制](work/mheg-review/source/VALIDATION.md)
- [開發規則](AGENTS.md) · [公開交接](HANDOFF.md) · [GitHub 同步](GITHUB-SYNC.md)

應用來源、測試同 Docker 建置全部擺喺 `work/mheg-review/source/`，記住保留呢個目錄結構呀～呢份導覽以 v0.32.28 來源快照為準（收錄 168 張背景圖、新增 480p 25/30 同 480p 50/60 1 Mbps 高效畫質模式，並已修復 DVB 字幕畫布自動適配同錄影交錯延遲、加入 `1seg` 同高畫質 H.264 模式，搜尋支援簡繁中文通搜，搜尋同節目表亦會用紅色 **錄影中** 同綠色 **已預約錄影** 標誌幫你一眼分清錄影狀態！）；上面啲截圖都係示範環境畫面，唔代表你收睇嘅所有頻道或者裝置都一定通過相容性認證。

## 鳴謝及授權說明

TaoHub 背後多得 Tvheadend、FFmpeg、libaribcaption、web-bml、MythTV FreeMHEG、Hls.js、CCExtractor 同好多其他開源組件撐場。如果你想再散佈，記得原封不動保留各個組件嘅來源同授權聲明，詳情睇返 [THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md) 同[授權文件](work/mheg-review/source/licenses/)就啱晒。

頁面上面見倒嘅電視節目畫面、台標同數據放送內容都屬於各自嘅權利人，唔會受到應用組件嘅開源授權涵蓋。想知更多可以望下[截圖說明](docs/screenshots/README.md)。

呢份介紹頁面嘅編排靈感亦都參考咗 [KonomiTV README](https://github.com/tsukumijima/KonomiTV) 以功能同畫面帶路嘅方式；不過文字同截圖通通都係介紹緊 TaoHub 自己，完全冇沿用任何 KonomiTV 嘅素材或者功能宣稱㗎！
