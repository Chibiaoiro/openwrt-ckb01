# oatp プロトコル仕様（CKB01）

SoftBank Air Terminal 5（OPPO CKB01、IPQ8072A + Qualcomm SDX55 モデム）で、
IPQ 側とモデム側を結ぶ純正チャネル **oatp** の仕様をまとめた文書です。
OpenWrt 移植では、モデム側永続領域 `/data` への設定・イメージ保存や、
モデム側でのコマンド実行、心拍（死活監視）がこのチャネルの上に乗っています。

公式仕様書は存在しないため、本書は実機観測と純正バイナリの静的解析から
再構成したものです。
各記述には根拠の種類を付けています。

- 【実測】実機で観測・確認したもの
- 【静的解析】純正バイナリの文字列・シンボルから確認したもの
- 【推定】根拠はあるが直接確認していないもの
- 【未確認】分かっていないもの

> ## ⚠ セキュリティ上の注意
>
> oatp には**認証も暗号化もありません**（後述）。このチャネルに到達できる者は、
> モデム側ファイルシステムの読み書きと、モデム側での任意コマンド実行ができます。
> リンクローカル区間（169.254.10.0/24）を LAN/WAN 側へブリッジ・転送したり、
> 外部から到達可能にしたりしないでください。

## 1. 概要

- oatp は OPPO 純正の IPQ↔SDX55 間チャネルで、ファイル転送・遠隔コマンド実行・
  心拍・ログ・工場情報取得といった複数のサービスから成ります【実測・静的解析】。
- 物理経路は PCIe 上の MHI `IP_SW0` チャネルで、IPQ 側にネットワーク
  インターフェース `mhi_swip0` として現れます【実測】。
  - IPQ 側: `169.254.10.1/24`
  - モデム側: `169.254.10.2`
  - MTU 16384【実測】
- 純正構成では、IPQ 側クライアント `oatprsync` とモデム側デーモン
  `oatprsyncd` がファイル転送を担います。モデム側では他にも
  `cmdagentd`（コマンド実行）、`service_daemon`（心拍監視）等の
  OPPO 系デーモンが常駐し、ServiceSdk 経由でサービスを登録しています【実測】。

## 2. トランスポート

- 形式は **素の TCP 上の Apache Thrift** です【実測】。
  - ライブラリは Thrift 0.12.0（`libthrift-0.12.0.so`）【静的解析】
  - TBufferedTransport（フレーミングなし）+ TBinaryProtocol（strict）+
    TMultiplexedProtocol【実測】
  - メッセージヘッダは `0x80010001`（CALL）/ `0x80010002`（REPLY）、
    続いてメソッド名とシーケンス番号。フィールドは型バイト
    （i32=8、string/binary=11、struct=12、list=15）+ フィールド ID（i16）+
    値、終端 0。例外は型 3（TApplicationException）【推定】
  - フレーミングが無いため、TCP ストリームをそのまま Thrift バイナリとして
    読めます。通信キャプチャではメソッド名・引数パス・応答中のファイル名が
    平文で読めました【実測】
- メソッド名はサービス名を接頭辞に付けた形（例: `OatpRsyncApi:rsync_listdir`）で
  送られ、応答では接頭辞が外れた素の名前（`rsync_listdir`）になります
  【実測】。心拍応答でも同様に `message:` 接頭辞を外す必要があります【推定】。

### ポート一覧

| ポート | 向き | 形式 / サービス | 用途 | 確認状況 |
|---|---|---|---|---|
| 19888 | 双方向 | Thrift `message:MsgSendAndRecieve`（SysDaemon / HeartBeatSignal） | 心拍 | 【実測】平文で観測。IPQ 側で待ち受け、モデム側へも接続する |
| 16999 | モデム→IPQ | Thrift `message:MsgSendAndRecieve`（Syslog / LogRecord） | モデムからのログ送信 | 当方構成では待ち受けなしでも安定稼働しており、必須ではない【実測】 |
| 20208 | IPQ→モデム | Thrift `OatpRsyncApi` | ファイル転送 | 【実測】キャプチャで平文確認 |
| 21666 | IPQ→モデム | Thrift `message:MsgSendAndRecieve`（CmdAgent / ExecCmd） | 遠隔コマンド実行 | 機能は日常運用で【実測】。ワイヤ形式の直接観測は【未確認】 |
| 65100 | IPQ→モデム | 素 TCP、CR 区切り JSON | 工場出荷情報の取得 | 当方では未実証【未確認】 |

## 3. ファイル転送（20208 / OatpRsyncApi）

モデム側 `oatprsyncd` が待ち受けます。パスはモデム側ファイルシステム上の
絶対パスで、`/data` 配下が永続領域です。`/oatptmp` は揮発 tmpfs です【実測】。

純正設定ファイル `oatpfs.json` では、モデム側 `/data/IPQ` と `/` が
`remotevfops` として `169.254.10.2:20208` にマップされています【静的解析】。

### 3.1 純正クライアント CLI

`oatprsync` の Usage 文字列から確定している 6 コマンドです【静的解析】。
`-g` / `-p` / `-l` / `-e` / `-d` は実運用で使用実績があります【実測】。

```
oatprsync -g ip[:port] local remote   # 取得（モデム→IPQ）
oatprsync -p ip[:port] local remote   # 送信（IPQ→モデム）
oatprsync -d ip[:port] remote         # 削除
oatprsync -s ip[:port] remote         # 意味は未確定（後述）
oatprsync -l ip[:port] remote         # 一覧
oatprsync -e ip[:port] param          # 遠隔コマンド実行（21666、後述）
```

`-l` の出力先頭数字は d_type で、ディレクトリ=4、通常ファイル=8、
シンボリックリンク=10 です【実測】。

`-s` の正確な意味は【未確認】です。クライアント側ラッパーのシンボルは
`OatpRsync::Sync(string, int)` で remote 引数を取る形に見えますが【静的解析】、
当方の運用では `-s` を使わず、sync は `-e "sync"` で行っています。

### 3.2 RPC 一覧

デーモンのシンボル文字列から、以下の 22 種の RPC が存在することが
分かっています【静的解析】。

```
rsync_open / rsync_read / rsync_write / rsync_close / rsync_lseek /
rsync_stat / rsync_statfs / rsync_listdir / rsync_mkdir / rsync_rmdir /
rsync_unlink / rsync_rename / rsync_access / rsync_fsync / rsync_sync /
rsync_copy / rsync_getstatus / rsync_keepalive /
rsync_gzopen / rsync_gzread / rsync_gzwrite / rsync_gzclose / rsync_gzoffset
```

このうち型定義まで判明しているのは 8 種です。

| RPC | 引数（フィールド番号:型） | 戻り値 |
|---|---|---|
| `rsync_open` | 1:string path, 2:i32 oflag, 3:i32 mode | struct{1:err_no, 2:fd} |
| `rsync_read` | 1:i32 fd, 2:i32 offset, 3:i32 size | struct{1:err_no, 2:string buf} |
| `rsync_write` | 1:i32 fd, 2:i32 offset, 3:string buf | struct{1:err_no, 2:length} |
| `rsync_close` | 1:i32 fd | struct{1:err_no} |
| `rsync_unlink` | 1:string path | i32 |
| `rsync_stat` | 1:string path | struct{1:err_no, 2:size, 3:atime, 4:mtime, 5:ctime, 6:mode} |
| `rsync_listdir` | 1:string path | struct{1:err_no, 2:list<{1:i32 d_type, 2:string d_name}>} |
| `rsync_sync` | （なし） | i32 |

残り 14 種（lseek / statfs / mkdir / rmdir / rename / access / fsync / copy /
getstatus / keepalive / gz 系 5 種）の型定義は【未確認】です。
推測で送らず、純正操作の通信観測から足すのが安全です。

付随する意味論【推定】:

- `rsync_read` / `rsync_write` の offset が 0 以上なら lseek(SEEK_SET) を
  先行させ、-1 なら現在位置から読み書きします。
- fd はデーモン側ハンドルで、約 60 秒のアイドルで閉じます【未確認・当方未実測】。
- 純正ツールは 32KiB チャンクで転送します【未確認・当方未実測】。
- err_no の体系は errno の素通しと【推定】されますが、エラー応答の実測は
  まだありません。

### 3.3 転送の意味論と注意点

- **アップロード後は sync が必須です。** 転送直後はモデム側キャッシュに乗っており、
  sync 前に電源を切ると「メタデータだけ commit されて中身が 0 バイト」の
  ファイルが残ることがあります【実測】。転送後は
  `oatprsync -e "sync"` 等でモデム側 sync を実行してください。
- モデム側デーモンの起動は心拍よりかなり遅く、起動直後は接続できません。
  当方の復元処理では最大 80 回 × 3 秒のプローブを行っています【実測】。
  クライアントは接続失敗を前提にリトライ設計にしてください。
- 大きなファイルの転送中は、相手側のメモリ・キャッシュ圧迫に注意が必要です。
  転送後に読み直して照合する（md5 等）運用を推奨します【実測に基づく運用知見】。

## 4. 遠隔コマンド実行（21666 / CmdAgent）

- `oatprsync -e` はファイル転送 API とは別系統で、ServiceSdk の
  `CallRemoteService` 経由でモデム側 `cmdagentd` の `ExecCmd` を呼びます
  【静的解析】。`cmdagentd` は内部で `system()` を呼びます【静的解析】。
- ワイヤ形式は、JSON
  `{"ApiName":"ExecCmd","RequestBody":"<cmd>","ServiceName":"CmdAgent"}`
  を Thrift の string 引数（フィールド 1）で送る形です【推定】。
- **stdout / stderr は返りません。** 応答 JSON の `ResponseBody` に
  終了コードの 10 進文字列が返るだけです【実測】。
  出力が必要な場合はモデム側ファイルへリダイレクトし、`-g` で回収してください。
- 実行ユーザーは、モデム側デーモン群が root で常駐していることから
  root と【推定】されます。任意コマンド実行が無認証で可能な点に注意してください。

## 5. 心拍（19888 / HeartBeatSignal）

- モデム側 `service_daemon` が死活監視を行い、IPQ 側は心拍への応答と
  モデム側への心拍送信の両方を担います【実測】。
  形式は Thrift `message:MsgSendAndRecieve` で、本文に
  `SysDaemon` / `HeartBeatSignal` / `SessionId` 等を含む JSON が
  平文で流れます【実測】。
- 接続は短命で、繰り返し接続し直す形です（TIME_WAIT の残存で確認）【実測】。
  観測では約 10 秒で心拍 2 回分が流れていました【実測】。
- モデム側は約 10 秒ごとに送信し、**7 回連続失敗または
  初回と異なる SessionId を受けると本体ごと強制リセット**するとみられます【推定】。
  当方ではこの条件を意図的に踏む検証はしていません（リセットを誘発するため）。
  SessionId は固定値で運用するのが安全です。
- 心拍が止まるとモデム側が基板ごとリセットするため、再起動・sysupgrade の
  終了処理では心拍停止のタイミングに注意が必要です【推定】。
  当方でも心拍は常駐必須として運用しています【実測】。
- 16999（Syslog / LogRecord、モデム→IPQ）は、
  当方構成では待ち受けなしでも長期間安定稼働しています【実測】。
  少なくとも現行構成では必須ではありません。モデムが実際に接続しに来ているか、
  接続拒否を許容しているかは【未確認】です。

## 6. 工場情報（65100）

- 素 TCP で `{"Keys":[...]}` + CR を送ると、値が配列で返る JSON + CR 形式
  とみられます【推定】。キー候補は ETH_MAC / WIFI_MAC / SN /
  WIFI_24G_SSID / WIFI_5G_SSID / WIFI_24G_PWD / WIFI_5G_PWD です【推定】。
- 当方では未実証です。返る値は個体識別子・秘密情報を含むため、
  取得・記録・公開には注意してください。

## 7. セキュリティ

- 20208（ファイル系）と 19888（心拍系）では、**暗号化・署名・認証情報の提示が
  一切ない**ことを通信キャプチャで確認しています【実測】。
- 純正クライアントには `liboatpsec.so` がリンクされており、AES / RSA /
  MD5 / SHA256 系のシンボル（`OatpCipherAES`、`OatpCipherRSA`、
  `DigestMD5`、`DigestSHA256` 等）を含みます【静的解析】。
  しかし上記 2 経路では使われていません【実測】。
  どの経路で有効なのか（別サービスか、ファイル単位の暗号化か、
  未使用の同梱か）は【未確認】です。
- 21666（コマンド実行）と 65100（工場情報）も、認証情報なしに使える前提で
  設計されていると【推定】されます（21666 は運用実績、65100 は未実証）。
- したがって、169.254.10.0/24 区間への到達性そのものが
  モデム側 root 相当の権限と等価です。この区間を外部へ露出させないでください。

## 8. 未確認事項

- 型定義が判明していない RPC 14 種
  （lseek / statfs / mkdir / rmdir / rename / access / fsync / copy /
  getstatus / keepalive / gzopen / gzread / gzwrite / gzclose / gzoffset）。
  gz 系（圧縮転送）が使われる条件も不明です。
- 純正 `-s` の正確な意味（sync か stat か、remote 引数の意味）。
- `liboatpsec` の暗号化が実際に使われる経路と鍵の出所。
- err_no の体系（errno 素通しかどうか）と、Thrift 例外が返る条件。
- fd のアイドルクローズ（約 60 秒とされる）の実測、純正ツールの
  チャンクサイズ（32KiB とされる）の実測。
- 16999 にモデムが実際に接続しに来ているか。
- 21666 / 65100 のワイヤ形式の直接観測と、65100 の応答仕様の全容。
- CmdAgent 以外に ServiceSdk 経由で呼べるモデム側サービスの一覧。
- モデム側デーモン（`oatprsyncd` 等）を置き換えられるか。
  現状は純正デーモンへの依存が残ります。
- ファームウェアの版による仕様差異の有無。

## 9. 実装上の注意（まとめ）

1. 接続失敗を前提にリトライする（デーモン起動は心拍よりかなり遅い）。
2. アップロード後は必ず sync し、可能なら読み直して照合する。
3. `-e` の出力はファイル経由で回収する。終了コードだけが返る。
4. 心拍は常駐させ、SessionId は固定する。停止は基板リセットに直結する。
5. 169.254.10.0/24 区間を外部へ露出させない。無認証で root 相当である。
6. 型定義の不明な RPC は推測で送らない。純正操作の観測から足す。
