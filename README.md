# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01）向けの OpenWrt ビルド一式です。SoC は IPQ8072A、モデムは Qualcomm SDX55 で、モデム側の仕組みを使って USB スティック無し起動と設定の永続化まで実現しています。

試験的な移植プロジェクトです。Release 1.0.7 では通常運用・電源断からの
復旧・設定の永続化を実機で確認しています。ただし 5G/4G データ通信など
未実装の機能があります。

## 機能・制限

| 項目 | 状態 |
|---|---|
| OpenWrt 起動 | 動作確認済み |
| LAN / SSH / LuCI（192.168.1.1） | 動作確認済み（ファイアウォール有効のまま利用可） |
| 初回 RAM ブート（USB スティック＋UART） | 動作確認済み |
| スティックレス起動（モデム側マスターから） | 動作確認済み |
| 設定の永続化・起動時の自動復元 | 動作確認済み |
| アプリの後付け（`/opt/apps`、再ビルド不要） | 対応（Release 1.0.0〜） |
| 電源断からの復旧 | 実証済み |
| 5G/4G データ通信 | **未対応**（モデムのデータパスが未再現。AP / ルーター用途向け） |
| IPQ 側 NAND（FACTORY / OPPO_DATA） | 本プロジェクトでは使用しない（調査した純正 U-Boot・カーネルでも使用を確認できなかった。詳細は [docs/development.md](docs/development.md)） |
| 内蔵 eSIM の変更 | 現在確認した QMI/MBIM 経由の経路では操作できなかった |

## 最新リリース

**Release 1.0.7**（2026-12-11、GitHub Release として公開）

- ファイル名：`uImage-initramfs.itb`
- サイズ：15.76 MiB（16,521,124 bytes）
- SHA256：`1ed838d9681aaee156079bac1f2d2ef6ea282710560ff5e2c90b3a1dbfc65dff`
- MD5：`801c2d155ea0c5b2d435bf4beac66742`
- イメージ内 `/etc/ckb01-release` に版情報を持ちます
  （1.0.7 のイメージ内スタンプは「1.0.7 candidate」表記です。
  実機検証済みのバイナリをそのまま公開しています）

### 1.0.3 からの主な変更

- Wi-Fi 予約メモリを 512MB 機向け構成（wcnss 95MB→55MB）に修正。
  実機で MemTotal が約 41.9MB 増加（370,984kB→412,884kB）を確認
- 設定保存の世代安全化：保存失敗時に前世代を壊さない
  （完全性チェックを通ったアーカイブだけを世代回転、
  3 世代保持、サイズ上限と除外規則）。復元側も世代フォールバックを強化
- 自動保存の時計ゲート（NTP 同期前の保存連発を修正）
- 軽量化：セルラー系・vnstat2・ddns・watchcat・iperf3 を削除。
  strongSwan/IKEv2 も削除
- VPN：WireGuard に加え OpenVPN（mbedTLS 版）を同梱
- zram swap を同梱（320MB / lzo-rle を既定に焼き込み）
- LuCI の HTTPS 待ち受けを 8443 に変更（80/443 を
  他用途に空けるため）
- cp210x ドライバを焼き込み

変更履歴の全体は [CHANGELOG.md](CHANGELOG.md) を参照してください。

### 既知の制限（従来通り）

- 5G/4G データ通信は未対応（AP / ルーター用途向け）
- 内蔵 eSIM の変更はできない

## 必要なもの

- FAT32 でフォーマットした USB メモリ
- UART コンソールへの接続手段（3.3V TTL の USB-UART 変換、ESP32 のシリアルブリッジ等）
- シリアルターミナル（115200 bps / 8N1）

## ビルド

**GitHub Actions**: Actions タブ → `build` → Run workflow。完了後、Artifacts から `uImage-initramfs.itb` をダウンロード。

**ローカル**:
```sh
./build.sh
```

## 初回インストール（RAM ブート）

IPQ 側のフラッシュ（SPI NOR）への書き込みはしません。RAM ブート単体では電源を切れば IPQ 側は純正の起動に戻ります（モデム側 `/data` を使うのは後述の「恒久化」の段からです）。

### UART 接続（要点）

- コンソールは本体底面・SIM スロット横の **micro-USB 形状のポート**です。USB デバイスとしては認識しません。中身は UART です
- 使うのは3本（黒＝GND、白＝本体 TX、緑＝本体 RX）。**赤（VBUS）は絶対に接続しない**
- 配線の詳細・注意事項は [docs/hardware.md](docs/hardware.md)

### 起動手順

1. USB メモリのルートに `uImage-initramfs.itb` を置く
2. UART を接続し、ターミナルを開く（115200 8N1）
3. 電源を投入し、直後から **`@` を連打**して U-Boot を止める（プロンプト `IPQ807x#` が出れば成功）
4. 以下を順に入力：

```
usb start
fatload usb 0:1 0x44000000 uImage-initramfs.itb
bootm 0x44000000
```

5. `- generating board file -` の表示のあと Enter を押すとコンソールが開きます

## 初回起動後の接続

- SSH：`ssh root@192.168.1.1`
- LuCI：http://192.168.1.1/
- root パスワードは未設定で出荷されます。初回ログイン後に `passwd` で必ず設定してください（パスワードは恒久化の設定アーカイブに含まれ、起動時に復元されます）

## 恒久化（スティックレス起動）

RAM ブートで動作を確認したら、イメージをモデム（SDX55）側の永続領域 `/data` に置くことで、スティック無しで起動できます。IPQ 側のフラッシュには書き込みませんが、モデム側 `/data` は使用・変更します。

要点：

1. 実行中の OpenWrt から `oatprsync` で `/data/uImage-initramfs.itb` を転送する
2. **モデム側で `sync` を実行する**（転送直後の電源断はファイル破損の原因になります）
3. 完全な電源断→再投入で、モデム自身が提示イメージを再構築し、新しいイメージで起動します

仕組みの詳細は [docs/persistence.md](docs/persistence.md)、ブート全体像は [docs/architecture.md](docs/architecture.md)。

設定の保存・復元と後付けアプリ（`/opt/apps`）も同じ仕組みの上で動きます。設定アーカイブには認証情報と鍵が含まれます。取り扱いには注意してください（詳細は docs/persistence.md）。

`/opt/apps` へのアプリ追加例: ESP32 を Bluetooth A2DP 送信機にする [esp32-uart-a2dp](https://github.com/Chibiaoiro/esp32-uart-a2dp) の uartrelay（arm64 静的バイナリ）を置くと、AirPlay / Spotify を Bluetooth スピーカーへ流せます。

## 純正への復帰

純正の `uImage-initramfs.itb` を同じ手順で `/data` に置き、電源を入れ直すだけです。ただし事前に純正イメージのバックアップを取得しておく必要があります。手順と、復元後に残るものの説明は [docs/recovery.md](docs/recovery.md)。

## トラブルシューティング

| 症状 | 確認事項 |
|---|---|
| U-Boot プロンプト（`IPQ807x#`）が出ない | UART の配線（TX/RX 逆転・GND 共通）、ボーレート 115200、電源投入直後からの `@` 連打 |
| `usb start` / `fatload` が失敗する | USB メモリの FAT32 形式、ファイル名と配置（ルート直下）、USB の再認識（`usb reset`） |
| 起動後に SSH 接続できない | PC 側の IP アドレス（192.168.1.x）、接続ポート（lan1/lan2）、ケーブル |
| 電源投入後に再起動を繰り返す | イメージの版とハッシュ、MSI パッチ適用有無（[docs/architecture.md](docs/architecture.md)） |
| 設定が復元されない | `/tmp/ckb01-settings.log` を確認 |
| 後付けアプリが起動しない | `/tmp/ckb01-apps.log` を確認 |

## ドキュメント

- [docs/architecture.md](docs/architecture.md) — ブートの全体像、IPQ とモデムの役割分担、MSI 問題と修正
- [docs/hardware.md](docs/hardware.md) — UART 配線の詳細、検証済み環境
- [docs/persistence.md](docs/persistence.md) — oatp の仕組み、設定の保存・復元、アプリ後付け
- [docs/recovery.md](docs/recovery.md) — 純正イメージのバックアップと復元
- [docs/development.md](docs/development.md) — NAND・eSIM・LAN の調査記録と開発経緯

## クレジット

CKB01 の OpenWrt 移植は下記の方々の成果の上に成り立っています。

- [musashino-build/openwrt](https://github.com/musashino-build/openwrt)（`devadd/ckb01` ブランチ）— 機種サポート本体
- [dangofactory](https://dangofactory.net) — Wi-Fi 有効化、ハートビート対策などの解析・実装
- [oldcat618/ckb01](https://github.com/oldcat618/ckb01) — 純正ダンプ、BDF
- [baiyunquan/SoftBank-Air-5-OpenWrt](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt) — PCIe MSI 問題の原因特定と修正（GICv2m 化）の A/B 検証

## ライセンス

OpenWrt 由来部分は GPL-2.0、本リポジトリのスクリプト類は MIT。
