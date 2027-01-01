# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01）向けの OpenWrt ビルド一式です。
SoC に **Qualcomm IPQ8072A**、モデムに **Qualcomm SDX55** を搭載しており、モデム側のストレージと転送機構を活用することで、**USB メモリなしでの自律起動（スティックレス起動）** と **設定・アプリの永続化** を実現しています。

> ⚠️ **試験的な個人移植プロジェクトです**
> 通常のホームルーター・Wi-Fi AP としての常時稼働、電源断からの自動復旧、設定の永続化を実機で実証済みですが、5G/4G セルラー通信など未対応の機能があります。

---

## 機能と制限

| 分野 | 項目 | 状態 | 備考 |
|---|---|---|---|
| **基本** | OpenWrt 自律起動 | ✅ 動作確認済み | モデム側マスターから USB なしで起動 |
| | 有線 LAN / LuCI / SSH | ✅ 動作確認済み | 初期 IP: `192.168.1.1`（ファイアウォール有効で即利用可） |
| | Wi-Fi（2.4GHz / 5GHz） | ✅ 動作確認済み | 両バンド 4x4。純正 BDF 適用済み、HE160 対応 |
| | 設定・鍵の自動復元 | ✅ 動作確認済み | 世代安全なアーカイブから起動時に自動復元 |
| | 後付けアプリ（`/opt/apps`） | ✅ 動作確認済み | 再ビルド不要でバイナリやサービスを追加可能 |
| | 電源断からの復旧 | ✅ 実証済み | 電源復帰時に自動起動、前世代フォールバックあり |
| **未対応** | 5G/4G モデムデータ通信 | ❌ **未対応** | MHI データパス未再現（有線ルーター / AP 向け） |
| | IPQ 側 NAND（FACTORY / OPPO_DATA） | ❌ **不使用** | 純正ソフトウェアでも未使用（詳細は [docs/development.md](docs/development.md)） |
| | 内蔵 eSIM プロファイルの変更 | ❌ **不可** | ファーム側のフィルタによりローカルからの変更不可 |
| | SIMロック解除 | ❌ **不可** | SPロックで通常のSoftBank SIMも拒否。試行回数に有限の上限あり（詳細は [docs/simlock.md](docs/simlock.md)） |

---

## リリース情報

### 公式最新版: Release 1.0.9（2026-12-13 公開）

ビルド基盤・安全性・検証基盤の改善一式（版スタンプ埋め込み、BDF
SHA256 照合、設定復元時のパス検証、単体テスト＋CI ゲート等。
詳細は [CHANGELOG.md](CHANGELOG.md)）。実機投入・全ゲート確認済み
（空きメモリ約 157 MB、全アプリ自動復帰、設定保存往復 OK）。

- **配布ファイル:** `uImage-initramfs.itb`
- **ファイルサイズ:** 15.68 MiB（16,436,580 bytes）
- **SHA-256:** `07b95b0afed560ae13c0e189ec09b75237fefa32c10fe41b5ceed60160e79dd6`
- **MD5:** `9fcb7a8fba5ccfde0e9159ecb8174065`
- **配布場所:** [GitHub Releases](https://github.com/Chibiaoiro/openwrt-ckb01/releases)
- **版スタンプについて:** 1.0.9 の公開済みイメージ内 `/etc/ckb01-release` は「1.0.9 (candidate, unreleased build)」とスタンプされていますが、バイナリ自体は正式な 1.0.9 実機検証済み成果物です
- **アップグレード / ロールバック:** 新しいイメージをモデム側 `/data/uImage-initramfs.itb` へ転送して sync し再起動（設定アーカイブは引き継がれます）。ロールバックは旧イメージを同じ手順で書き戻してください

---

## 必要なもの

1. **FAT32 形式の USB メモリ**（初回 RAM ブート用）
2. **UART コンソール接続ケーブル**（3.3V TTL USB-UART 変換器、または ESP32 シリアルブリッジなど）
3. **シリアル通信ソフト**（Tera Term、minicom、PuTTY 等: 115200 bps / 8N1）

---

## ⚠️ 重要：ハードウェア接続の注意

本体底面・SIM スロット横の **micro-USB 形状ポート** がシリアルコンソールです（USB デバイスではありません）。

```
本体ポート（micro-USB）                USB-UART 変換器（3.3V TTL）
┌──────────────────┐                ┌──────────────────┐
│  黒（GND）       ├────────────────┤  GND（必須共通） │
│  白（D− / 本体TX）├───────────────▶│  RX              │
│  緑（D＋ / 本体RX）│◀───────────────┤  TX              │
│  赤（VBUS）      │   【接続禁止】   │  VBUS (5V/3.3V)  │
└──────────────────┘                └──────────────────┘
```

> 🛑 **警告：赤線（VBUS）は絶対に接続しないでください。故障の原因になります。**
> 配線や端子の詳細は [docs/hardware.md](docs/hardware.md) を参照してください。

---

## クイックスタート

### ステップ 1: 初回 RAM ブート（USB ＋ UART）

IPQ 側の SPI NOR フラッシュは書き換えません。電源を切れば純正状態に戻る安全な起動方法です。

1. FAT32 フォーマットした USB メモリのルート直下に `uImage-initramfs.itb` を配置し、本体の USB ポートに挿入します。
2. UART コンソールを接続して PC でターミナルを開きます（115200 bps, 8N1）。
3. 本体の電源を投入し、直後から **`@` キーを連打** して U-Boot プロンプト（`IPQ807x#`）で止めます。
4. U-Boot プロンプトで以下を実行します:
   ```text
   usb start
   fatload usb 0:1 0x44000000 uImage-initramfs.itb
   bootm 0x44000000
   ```
5. コンソールに `- generating board file -` と出た後、Enter を押すと OpenWrt シェルに入れます。

### ステップ 2: 初期アクセスとパスワード設定

- **LAN 接続:** PC を本体の LAN ポート（lan1 / lan2 のいずれか）に接続します（DHCP で 192.168.1.x が割り振られます）。
- **Web UI (LuCI):** `http://192.168.1.1/`
- **SSH 接続:** `ssh root@192.168.1.1`
- **パスワード設定:** 初期パスワードは空です。ログイン後、必ず `passwd` で root パスワードを設定してください（恒久化の設定アーカイブに含まれ、起動時に復元されます）。

---

## 恒久化（USB スティックなし起動）

RAM ブートで正常動作を確認したら、モデム（SDX55）側の永続領域 `/data` にイメージを転送し、以後は USB メモリなしで自律起動できるようにします。

> ⚠️ **恒久化の前に、必ず純正イメージのバックアップを取得してください（手順は [docs/recovery.md](docs/recovery.md)）。**

### 恒久化の手順

1. 稼働中の OpenWrt 上で、新しいイメージをモデム側へ転送します:
   ```sh
   oatprsync -p 169.254.10.2 /tmp/uImage-initramfs.itb /data/uImage-initramfs.itb
   ```
2. **モデム側で必ず `sync` を実行します（極めて重要）:**
   ```sh
   oatprsync -e 169.254.10.2 "sync"
   ```
   > 🛑 **警告: 転送直後の `sync` を怠って電源を切ると、ファイルの中身が空になり起動不能になることがあります。**
3. 完全な電源断（AC アダプタを抜く）➔ 数秒待って再投入します。
4. モデム側の純正初期化スクリプトが提示用マスターイメージを自動再構築し、以後は電源を入れるだけで OpenWrt が起動します。

IPQ 側のフラッシュには書き込みませんが、モデム側 `/data` は使用・変更します。仕組みの詳細は [docs/persistence.md](docs/persistence.md)、ブート全体像は [docs/architecture.md](docs/architecture.md) を参照してください。

---

## 設定保存とアプリ後付け

- **設定の保存:**
  ```sh
  ckb01-save
  ```
  ネットワーク設定、パスワード、秘密鍵、および `/opt/apps` 配下がモデム側の `ckb01-settings.tgz` に世代管理（最大3世代＋検証済み候補）付きで安全に保存されます。
- **自動保存（ckb01-autosave）:**
  バックグラウンドで変更を監視し（5分間隔でチェック、NTP 同期前はゲートで抑制）、変更があれば自動で世代安全に保存します。電源を切る直前の確実な保存には手動実行が確実です。
- **アプリの後付け:**
  `/opt/apps/<アプリ名>/start.sh` を配置して `ckb01-save` を実行するだけで、次回起動時から自動実行されます（OS の再ビルドは不要です）。
  - *実例:* [esp32-uart-a2dp](https://github.com/Chibiaoiro/esp32-uart-a2dp) の `uartrelay`（arm64 静的バイナリ）を配置すると、AirPlay / Spotify の音声を Bluetooth スピーカーへ流せます。

> 🔒 **セキュリティ上の注意:** 設定アーカイブには root の認証情報や Dropbear の秘密鍵が含まれます。公開の場にアップロードしないでください。詳細は [SECURITY.md](SECURITY.md) を参照してください。

---

## 純正ファームウェアへの復帰

事前に退避しておいた純正の `uImage-initramfs.itb` を、恒久化と同じ手順でモデム側 `/data` に転送して sync し、電源を入れ直すだけで純正状態に戻ります。IPQ 側のフラッシュは書き換えていないため、IPQ 側に復元作業は不要です（詳細は [docs/recovery.md](docs/recovery.md)）。

---

## ソースからのビルド

**GitHub Actions**: Actions タブ → `build` → Run workflow。完了後、Artifacts から `uImage-initramfs.itb` をダウンロードします（push / PR 時は lint のみ実行されます）。

**ローカル**:

### 必要ツール
- Linux 環境（Ubuntu 24.04 ※CI と同版 / Debian 12 等）
- `git`, `curl`, `7z` (p7zip-full), `python3`、および OpenWrt ビルド依存（`build-essential` 等。CI の導入コマンドは [`.github/workflows/build.yml`](.github/workflows/build.yml) を参照）

### ビルド実行
```sh
# リポジトリのクローン
git clone https://github.com/Chibiaoiro/openwrt-ckb01.git
cd openwrt-ckb01

# ビルド前単体テスト（数秒で完了、実機・OpenWrt ツリー不要）
python3 -m unittest discover -s tests

# ビルド（版スタンプは "candidate" 表記）
./build.sh

# 正式リリース版としてビルドする場合
CKB01_RELEASE_OFFICIAL=1 ./build.sh
```

成果物は `out/` ディレクトリに `uImage-initramfs.itb`、`SHA256SUMS`、`ckb01-release.txt`（版スタンプ）として出力されます。

---

## トラブルシューティング

| 症状 | 確認事項 |
|---|---|
| U-Boot プロンプト（`IPQ807x#`）が出ない | UART の配線（TX/RX 逆転・GND 共通）、ボーレート 115200、電源投入直後からの `@` 連打 |
| `usb start` / `fatload` が失敗する | USB メモリの FAT32 形式、ファイル名と配置（ルート直下）、USB の再認識（`usb reset`） |
| 起動後に SSH 接続できない | PC 側の IP アドレス（192.168.1.x）、接続ポート（lan1/lan2）、ケーブル |
| 電源投入後に再起動を繰り返す | イメージの版とハッシュ、MSI パッチ適用有無（[docs/architecture.md](docs/architecture.md)） |
| 設定が復元されない | `/tmp/ckb01-settings.log` を確認 |
| 後付けアプリが起動しない | `/tmp/ckb01-apps.log` を確認 |

---

## ドキュメント一覧

| ドキュメント | 内容 |
|---|---|
| [docs/architecture.md](docs/architecture.md) | ブートシーケンスの全体像、IPQ とモデムの役割、PCIe MSI（GICv2m）問題の解説 |
| [docs/hardware.md](docs/hardware.md) | UART ピンアサイン、電源仕様、Wi-Fi 4x4 / HE160 実測性能 |
| [docs/teardown.md](docs/teardown.md) | 分解写真とチップ構成（SDX55 / Jeju MCP / SPI フラッシュ等） |
| [docs/persistence.md](docs/persistence.md) | oatp 通信、設定アーカイブの世代管理、大容量アプリの squashfs 分離運用 |
| [docs/recovery.md](docs/recovery.md) | 純正イメージのバックアップ・復元手順、トラブル時の復帰方法 |
| [docs/squashfs-hybrid.md](docs/squashfs-hybrid.md) | OS 圧縮化（squashfs + overlay pivot）の設計、実装で踏んだ教訓 |
| [docs/development.md](docs/development.md) | NAND・eSIM・LAN・電源断の技術調査記録と開発タイムライン |
| [docs/simlock.md](docs/simlock.md) | SIMロック（SPロック）の調査結果。verify_left=255は表示の頭打ちで試行回数は有限 |
| [docs/oatp.md](docs/oatp.md) | IPQ↔モデム間の純正チャネル oatp のプロトコル仕様（Thrift、ポート、RPC、セキュリティ） |
| [CHANGELOG.md](CHANGELOG.md) | バージョンごとの詳細な変更点 |
| [SECURITY.md](SECURITY.md) | 設定アーカイブの機密性、漏洩時の鍵失効・交換手順 |

---

## クレジット・謝辞

本プロジェクトは、先人の方々の解析・実装成果の上に成り立っています。

- **[musashino-build/openwrt](https://github.com/musashino-build/openwrt)** (`devadd/ckb01` ブランチ) — 機種サポート本体と移植の起点
- **[dangofactory](https://dangofactory.net)** — Wi-Fi 有効化、モデムハートビート対策の解析と実装
- **[oldcat618/ckb01](https://github.com/oldcat618/ckb01)** — 純正ファームウェアのダンプ解析、Wi-Fi BDF の提供
- **[baiyunquan/SoftBank-Air-5-OpenWrt](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt)** — PCIe MSI 配送問題の原因究明と GICv2m への切り替えによる安定化実証

## ライセンス

- OpenWrt 由来コード: GPL-2.0
- 本プロジェクト固有のスクリプト・ツール類: MIT License
