<div align="center">

# TaoHub

**Live TV. Your way.**

テレビ・ラジオのライブ視聴、録画再生、放送字幕、データ放送を一つのプレーヤーにまとめる、セルフホスト型の Tvheadend Web クライアント。

[English](README.md) · [繁體中文（香港）](README.zh-HK.md) · **日本語**

[開発のきっかけ](#開発のきっかけ) · [主な機能](#主な機能) · [スクリーンショット](#スクリーンショット) · [インストール](#インストール) · [ドキュメント](#ドキュメント)

</div>

### テレビのライブ視聴

![TaoHub のライブ視聴画面とチャンネル一覧](docs/screenshots/01-live-tv.png)

自分の Tvheadend サーバーに、パソコン・スマートフォン・タブレットのブラウザーから接続。放送中の番組を探し、チャンネルを切り替え、ラジオや録画番組を楽しめます。リモコン操作向けの独立した Android／Android TV クライアントもあります。

TaoHub は**ご自身で用意した Tvheadend に接続するクライアント**です。チャンネル、契約、チューナー、放送ストリームは提供しません。スクリーンショットの番組やチャンネルは既存環境での表示例であり、ソフトウェアに付属するものではありません。

## 開発のきっかけ

最初は、**「Tvheadend でも KonomiTV のようにテレビを見たい」**という気持ちからでした。

私は Tvheadend を使ってパソコンやスマートフォンでテレビを見ていましたが、インターレース放送を滑らかに表示するために、VLC の設定を何度も調整するのが面倒になっていました。一方、KonomiTV で日本のテレビを見ると、サーバー側の GPU がデインターレースを処理してくれるので、とても快適でした。

そこで、自分の Tvheadend サーバーを見直しました。NUC の中には Intel GPU がある。それなら、これを使えばいいのでは？ サーバーで処理して、50／59.94／60 fps の滑らかな映像を端末に届ける。そんな発想から TaoHub ができました。放送が持っているフィールドごとの動きを保つためのもので、もともと 30 fps の映像をフレーム補間する機能ではありません。

もう一つ、**中国の DTMB 放送など、AVS+ のテレビチャンネルを普段の端末でも気軽に見たい**という思いもありました。

**TaoHub は「Hu Tao's Hub」、胡桃（フータオ）の居場所という意味です。** 私は胡桃が好きなので、名前や文面にも少し遊び心を入れました。あのヒルチャールの歌も、少しだけ。

> 大丘丘病了，二丘丘瞧……

ヒントをくれた [KonomiTV](https://github.com/tsukumijima/KonomiTV) と開発者の皆さん、本当にありがとうございます。TaoHub は私が作っている Tvheadend 向けの独立したプロジェクトです。胡桃に関する表現は非公式のファンによるものです。

## 主な機能

- **テレビ・ラジオのライブ視聴**：チャンネルタグ、お気に入り、検索、最近の視聴、放送中・次の番組情報、Tvheadend の情報を使った番組表。
- **録画再生**：完了した録画の検索、シーク、前回位置からの再開、権限に応じた元ファイルのダウンロード。
- **放送字幕**：日本の ARIB 字幕、DVB ビットマップ字幕、ATSC クローズドキャプション。利用可否は入力と導入済みのメディアツールに依存します。
- **二言語字幕**：日本語 ARIB／英語 ATSC の原文と翻訳を一緒に表示。中国リージョンの Qwen-MT（Qwen-MT-Flash を含む）で、簡体字中国語・繁体字中国語・広東語を選べます。ご自身の API 認証情報が必要で、提供元の料金が発生する場合があります。
- **データ放送**：日本の BML と香港の MHEG-5 に部分対応。色ボタン、方向キー、数字、OK、戻るで操作できます。BML の一部オンライン機能は、制御されたサーバー側ブリッジ経由で接続確認や HTTP(S) 通信を行います。管理者は **Always Allow** を設定して確認の繰り返しを省略できます。MHEG-5 のネットワーク対話機能は未実装です。
- **画質・音声設定**：H.264／HEVC 出力、ビットレート、解像度、フレームレート、音声トラック、音声のみの再生。Intel GPU 処理と CPU フォールバックに対応し、対応するデインターレース経路で 50／59.94／60 fps を維持します。ハードウェア能力とアカウント制限は適用されます。
- **AVS+ 再生**：任意の `--avs-plus` メディアビルドで対応。私の中山 DTMB 554 MHz の受信環境を例として紹介しています。
- **日常の視聴に便利な操作**：指定時間以上の停止で自動再接続、任意のスリープタイマー、ローカルにインストールした VLC への HLS 引き継ぎ。
- **表示のカスタマイズ**：クラシック／テレビ風テーマ、中国語・日本語・英語それぞれのフォント、サーバー既定値と個人設定。Noto、霞鶩文楷、Liberation などのオープンライセンスフォントを同梱。
- **複数の Tvheadend**：サーバーに名前を付け、サイドメニューで切り替え、ユーザーごとに利用可能なサーバー／チャンネルを指定。視聴者ごとに独立して切り替わり、別サーバーのチャンネル一覧は混ざりません。
- **アカウントとアクセス管理**：管理者／ユーザー、ゲストネットワーク、チャンネル権限、ビットレート・解像度・フレームレート・同時視聴数の上限。
- **Web・PWA・テレビ**：ブラウザー視聴、任意の HTTPS／PWA 入口、リモコン操作とチャンネルタグ選択に対応する Android TV UI。

## スクリーンショット

### 今、見たい番組を探す

チャンネルグループから放送中の番組を探し、プレーヤーの横にチャンネル一覧を表示できます。

![チャンネルタグと放送中の番組を表示するホーム画面](docs/screenshots/05-channel-home.png)

### 番組表

チャンネルタグ、日付、時刻で番組表を絞り込み、表示中の時間帯を検索できます。お気に入りだけを表示したり、**Now** で現在の時間帯に戻ることもできます。番組表は海外チャンネルも含め、現在は香港時間（UTC+8）で表示します。

![時間軸とチャンネルタグで閲覧する番組表](docs/screenshots/13-programme-guide.png)

### 録画ライブラリー

**Recordings** は Tvheadend で完了した録画を表示する読み取り専用の一覧です。番組名やチャンネルで検索し、録画日時と長さを確認して再生できます。権限があれば元ファイルをダウンロードすることも可能です。録画ファイル自体は Tvheadend 側に保存されたままです。

![録画一覧、検索、元ファイルのダウンロード](docs/screenshots/14-recordings.png)

### 録画の再生

録画プレーヤーにはタイムライン、30 秒送り／戻し、再生位置の保存があります。シーク、再開、設定変更時には選択位置から新しいストリームを準備します。画質、音声、字幕、アカウント上限はライブ視聴と共通です。VLC への引き継ぎもできますが、TaoHub が保存する Web の再生位置と VLC の再生位置は別です。録画予約や削除は Tvheadend で行います。

![シークバーと録画サイドバーを備えた録画プレーヤー](docs/screenshots/15-recording-player.png)

### 香港 MHEG-5 データ放送

番組と一緒に放送アプリケーションを開き、画面上のリモコンで操作できます。以下は TVB の株価照会と TVBar の例です。

#### 株価照会

番組を見ながら、放送の株価情報を調べられます。

![MHEG-5 株価照会](docs/screenshots/03-mheg-stock.png)

#### TVBar

天気、市況、ニュースを TVBar で確認できます。

![MHEG-5 TVBar](docs/screenshots/04-mheg-tvbar.png)

### 日本の BML データ放送・オンライン機能

放送局のメニューや天気情報を表示し、放送アプリケーションに合わせて映像の表示領域も変更します。地域設定やオンライン機能は、放送サービスと受信機設定に応じて動作します。

#### 日本テレビ：メニューと天気

![日本テレビの BML メニューと天気情報](docs/screenshots/06-bml-ntv.png)

#### NHK：オンライン機能

![NHK の通信機能についての BML ページ](docs/screenshots/10-bml-nhk.png)

BML はサンドボックスから直接通信せず、サーバーの制御されたブリッジを利用します。ネットワーク利用と **Always Allow** は管理者が設定します。すべての放送局のサービス、外部アプリ、ネットワーク対話機能を保証するものではありません。

BML／MHEG-5 は部分的な実装であり、認証済みテレビ受信機の代替ではありません。チャンネルをまたぐ操作など、利用できない機能があります。動画のネイティブ全画面や外部プレーヤーには、Web のデータ放送 UI は含まれません。

### 二言語字幕

二言語モード（Bilingual）は選択した字幕トラックから原文の言語を自動判定します。ARIB は日本語、ATSC CC は英語で、翻訳先は保存した設定を使います。どちらも同じ表示設定で原文と訳文を一緒に表示します。フォント、文字サイズ、背景の不透明度、翻訳字幕の位置を調整でき、既定位置へのリセットもできます。元の放送字幕の描画は別の選択肢として残しています。

![背景付きの日本語原文と広東語翻訳字幕](docs/screenshots/09-bilingual-captions.png)

#### オリジナルの日本語字幕

放送そのままの ARIB 字幕を選ぶこともできます。

![日本語 ARIB 放送字幕](docs/screenshots/07-arib-captions.png)

#### 日本語字幕の背景

暗い半透明の背景を付けて、文字を読みやすくできます。

![半透明の暗い背景を付けた日本語字幕](docs/screenshots/08-arib-background.png)

### ATSC／北米のテレビ

私は北米のテレビにも TaoHub を使っています。Tvheadend で受信した CITY HD や NBC も、ほかのチャンネルと同じ画面で見られます。放送の受信は Tvheadend、ブラウザー向けの再生処理は TaoHub が担当します。

#### CITY HD

![トロントの映像を表示する CITY HD のライブ再生](docs/screenshots/17-atsc-live.png)

#### NBC

![TaoHub での NBC ライブ再生](docs/screenshots/19-atsc-nbc.png)

#### オリジナルの英語クローズドキャプション

同梱の CCExtractor で、埋め込まれた **CEA-608／CEA-708 クローズドキャプション**に対応しています。**Playback settings → Subtitles** で CC トラックや 708 サービスを選び、**Detect tracks** で有効なサービスを探せます。元のストリームに字幕データが残っていることが必要です。

![CITY HD の英語クローズドキャプション](docs/screenshots/16-atsc-closed-captions.png)

#### ATSC 字幕の翻訳

翻訳サービスを設定すれば、英語の原文と中国語・広東語の訳文を一緒に見られます。音声認識や文字起こしではなく、すでにある字幕の文字を翻訳します。ご自身の API 認証情報が必要で、利用上限や提供元の料金が適用されます。

![英語クローズドキャプションと中国語翻訳](docs/screenshots/18-atsc-bilingual.png)

#### Closed Caption の設定

サイドメニューの **Closed captions** から、CEA-608／CEA-708 字幕の見た目を調整できます。管理者が保存すると、サーバーを使う全員に共通の設定になります。

- 放送の位置に従うか、**Bottom centre** で画面下部の中央に表示。
- 等幅・サンセリフ・セリフのフォントと、75～200% の文字サイズ。
- 放送の文字色を使うか、文字色・背景色を自分で指定。
- 背景の不透明度は透明から不透明まで調整でき、単語間の空白にも背景が付きます。
- 文字の縁は、なし・影・輪郭から選べます。その場でプレビューを確認できます。

![サーバー共通の CEA-608／CEA-708 字幕設定](docs/screenshots/20-closed-caption-settings.png)

この設定は CC 用で、ARIB／DVB 字幕の見た目は変わりません。動画のネイティブ全画面では、端末側の字幕設定が使われる場合があります。

### ラジオと、トロントの風景

写真の背景を眺めながらラジオを聴き、横の番組表で放送予定を確認できます。テレビチャンネルにも音声のみの再生があります。

ラジオや読み込み画面の写真の多くは、**私が住んでいるトロント（Toronto, where I live）**で撮りました。主に City of Toronto、**416／647** エリアの風景です。ラジオを聴いたり、チャンネルを待ったりする時間に、私の暮らす街の景色も楽しんでもらえたらうれしいです。

![写真の背景と番組予定を表示するラジオ再生](docs/screenshots/11-radio.png)

### 視聴環境に合わせた設定

画質、音声、字幕、自動再接続まで調整したり、全体の既定値を利用したりできます。選択可能な処理は、サーバーとメディアビルドによって異なります。

![画質、再接続、音声、字幕の設定](docs/screenshots/02-playback-settings.png)

### AVS+ 再生 — 中山 DTMB

![私の中山 DTMB 環境での CCTV-2 再生](docs/screenshots/12-avs-playback.png)

**AVS+ 再生に対応しています。** 任意の `--avs-plus` メディアビルドでデコーダーを追加できます。上の例は私の**中山 DTMB 554 MHz** の受信環境での再生例です。

AVS+ 入力はソフトウェアデコーダーで処理し、対応環境では出力処理／エンコードに Intel GPU を利用できます。AVS2 は別の実験的 CPU overlay です。標準ビルドは AVS3／DRA を提供せず、GPU エンコードが入力形式のハードウェアデコードを意味するわけではありません。[メディア機能の説明](work/mheg-review/source/AVS-DRA.md)も参照してください。

## インストール

[GitHub Releases](https://github.com/HKQR916/taohub/releases/latest) に、すぐダウンロードできる**ソースインストールパッケージ**を用意しました。Ubuntu と Synology で同じものを使えます。リポジトリを clone する必要はありません。

アプリ、フォント、背景写真、デコーダーのソース、ライセンス文書を含みます。Docker イメージはサーバー上でビルドするので、初回はインターネット接続、ディスク容量、少し時間が必要です。ご自身の設定済み **Tvheadend サーバー**も用意してください。

インストールするサーバーに SSH で入り、TaoHub を保存したいフォルダーに移動して、下のコマンドを実行します。ダウンローダーには Bash、curl、tar、sha256sum が必要です。アーカイブは Release のスクリプトに埋め込まれた SHA256 と照合してから展開します。

### Ubuntu 22.04+

このコマンドでダウンロードからインストールまで進められます。

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform ubuntu --avs-plus
```

### Synology DSM

先に DSM のパッケージセンターで **Container Manager**（または Docker）をインストールし、SSH を有効にします。TaoHub を置きたいフォルダーで実行してください。

```bash
curl --fail --location --proto '=https' --tlsv1.2 https://github.com/HKQR916/taohub/releases/latest/download/install-taohub.sh -o install-taohub.sh && sudo bash install-taohub.sh --platform synology --avs-plus
```

どちらも **AVS+ 対応込み**で、Intel GPU／CPU モードは自動検出します。明示的に選ぶ場合は `--intel` または `--cpu` を追加してください。x86-64／ARM64 に対応しますが、ハードウェア処理や実時間の性能は機種によって異なります。root で実行する場合は `sudo` を省略できます。

既定の展開先は現在のフォルダー内の `./harbour-tv` です。別の場所にする場合は `--directory /path/to/harbour-tv` を追加してください。親フォルダーは事前に作成しておきます。`--download-only` なら、取得・検証・展開だけで、インストーラーは起動しません。

既存のディレクトリは上書きしません。更新する場合は、元の設定、Compose、overlays、データを維持して[更新手順](work/mheg-review/source/README.md)に従ってください。既存環境の置き換えに新規インストールコマンドを使わないでください。

先に展開だけしたい場合は、上のコマンドに `--download-only` を追加してください。最新版の取得と検証まで行い、インストールは始めません。その後 `cd harbour-tv` で移動し、Ubuntu は `sudo bash install.sh --avs-plus`、Synology の新規環境は `sudo bash install-synology.sh --avs-plus` を実行します。最新 Release からバージョン付きアーカイブと SHA256SUMS を直接選ぶこともできます。アーカイブ内は `harbour-tv/`、Git 内は `work/mheg-review/source/` という配置です。

### 初回起動

1. プライベートネットワークで `http://<server-address>:8787` を開きます。
2. **Connection settings** に Tvheadend のアドレスと認証情報を入力します。
3. 公開する前に管理者とアクセス規則を設定します。
4. チャンネルを選び、必要なら **Playback settings** を調整します。

接続済みの Tailscale があり条件を満たす場合は、任意の HTTPS／PWA 入口も使えます。HTTP はそのまま残ります。直接公開する HTTPS は、下の専用ガイドを参照してください。

## クライアントと互換性

| クライアント | 備考 |
| --- | --- |
| パソコン／モバイルブラウザー | コーデックと全画面の対応はブラウザーによって異なります。 |
| PWA | 信頼された HTTPS オリジンと対応ブラウザーが必要です。 |
| Android／Android TV | 独立したクライアントのソースとビルド手順を提供。TaoHub サーバーが必要です。 |
| VLC | 視聴端末への VLC の導入が必要です。デスクトップでは初回のプロトコルハンドラー設定が必要で、プレイリスト／リンクの代替手段もあります。 |

通常の Android TV 再生はサーバーの処理経路を使います。端末側のネイティブデコードは制限付きの管理者向け実験であり、汎用のサーバートランスコード代替ではありません。対応形式と実機確認が必要な範囲はクライアントの説明を参照してください。

## ドキュメント

- [アプリケーション README・バージョン履歴](work/mheg-review/source/README.md)
- [Android／Android TV クライアント](work/mheg-review/source/android-client/README.md)
- [VLC／外部プレーヤーの設定](work/mheg-review/source/EXTERNAL-PLAYER.md)
- [Tailscale HTTPS／PWA](work/mheg-review/source/TAILSCALE-HTTPS.md)
- [直接公開する HTTPS](work/mheg-review/source/PUBLIC-HTTPS.md)
- [メディア機能と AVS の制限](work/mheg-review/source/AVS-DRA.md)
- [検証記録と既知の制限](work/mheg-review/source/VALIDATION.md)
- [開発規則](AGENTS.md) · [公開引き継ぎ](HANDOFF.md) · [GitHub 同期](GITHUB-SYNC.md)

アプリケーション、テスト、Docker ビルドは `work/mheg-review/source/` にあります。このディレクトリ構成を維持してください。本紹介は v0.32.8 ソーススナップショットを対象とし、スクリーンショットはすべてのチャンネルや機器の動作保証ではありません。

## 謝辞とライセンスに関する注記

Tvheadend、FFmpeg、libaribcaption、web-bml、MythTV FreeMHEG、Hls.js、CCExtractor などのオープンソースプロジェクトを利用しています。再配布時にはソースと各ライセンス表記を維持してください。[THIRD_PARTY.md](work/mheg-review/source/THIRD_PARTY.md)と[ライセンス文書](work/mheg-review/source/licenses/)を参照してください。

スクリーンショットは私の環境で撮ったものです。放送番組、放送局ロゴ、データ放送の内容はそれぞれの権利者に帰属し、アプリケーションコンポーネントのライセンス対象ではありません。[スクリーンショットの説明](docs/screenshots/README.md)も参照してください。

本ページは [KonomiTV README](https://github.com/tsukumijima/KonomiTV) の機能と画面を中心に紹介する構成にも着想を得ています。文章とスクリーンショットは TaoHub のもので、KonomiTV の素材や機能の説明を流用したものではありません。
