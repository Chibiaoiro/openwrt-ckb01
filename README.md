# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01 / IPQ8072A）向けの OpenWrt ビルド一式。
GitHub Actions で USBブート用 initramfs イメージがビルドできます。

## 現状（2026-12-06）

**試験的なプロジェクトですが、安定動作まで到達しました。**

- **2026-12-05、実機で安定動作を確認**：`heartbeat ok` が 9 秒間隔で流れ続け、66 回連続成功・10 分以上再起動なし（それ以前のビルドは全て電源投入から約1〜4分でモデム側監視に強制リブートされていました）
- **USB スティック無しでの自律起動と設定の永続化を達成**（2026-12-05）：純正の更新機構（モデム側 `/data` にイメージを置くとモデム自身が提示イメージを再構築する仕組み）を使って自作イメージをモデム内蔵のマスターにし、電源投入だけで OpenWrt が起動する状態になりました。設定一式もモデム側 `/data` に保存・復元する方式で、スティックは不要です（詳細は「恒久化」節）
- 強制リブートの根本原因は **PCIe の MSI 配送**でした。モデム（SDX55）が DMA で書く完了イベントの一部が、PCIe コントローラ内蔵の MSI コントローラ（DWC）に捕捉されず、MHI チャンネルが全て RUNNING でもモデム側サービスが一切応答しない状態になっていました
- 修正は DTS で PCIe0 の `msi-parent` を DWC 内蔵から SoC の **GICv2m** に切り替えることです（`patches/0997-ckb01-dts-msi-gicv2m.patch`）。この原因特定と A/B 検証は [baiyunquan](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt) 氏によるもので、[Issue #1](https://github.com/Chibiaoiro/openwrt-ckb01/issues/1) で共有していただきました
- モデム側は完全な純正状態のままです（ウォッチドッグや service_daemon の改変なし）。ハートビートが実際に流れれば、純正の監視でも落ちないことを確認しました
- 併せて、MHI のチャンネル構成を純正準拠の qcom v1 セットへの切り替え（`patches/0995-mhi.patch`）、MHI の runtime PM 無効化（`patches/0996-...patch`）、ハートビート用デーモンの修正版（応答側の peer 設定・タイムアウト付き接続）も取り込んでいます

## 残っている課題

- **IPQ 側 NAND（FACTORY / OPPO_DATA）の読み書きは未達成**：DTB で NAND コントローラを有効化すると純正 U-Boot が bootm 中に固まり、起動後に DT オーバーレイで有効化すると mainline の `qcom_nandc` プローブが最初の BAM レジスタ取引で SoC ごと固まります（デバイス生成・pinctrl までで止める分には正常に適用可能で、プローブ内部が原因と切り分け済み）。通常の IPQ807x 機と違い、本機の起動チェーン（SPI NOR → USB ブート）は NAND に一切触れないため、ブートローダ側で QPIC/BAM が初期化されていないことが決定的な差異とみられます。設定保存の実需はモデム側 `/data` で代替できているため、この件は一旦棚上げしています
- **5G/4G のデータ通信は動きません**（モデムのデータパスが未再現）。AP / ルーター用途向けです
- 内蔵 eSIM の旧 SoftBank Air プロファイルは解約済みで登録拒否されることを確認しました。また内蔵 eUICC はモデム経由では SGP.22 の LPA から到達できず（ISD-R への論理チャネルが QMI/MBIM 両方で遮断）、他社 eSIM の投入も不可と判明しています

## ビルド

**GitHub Actions**: Actions タブ → `build` → Run workflow。完了後、Artifacts から `uImage-initramfs.itb` をダウンロード。

**ローカル**:
```sh
./build.sh
```

## インストール（RAMブート）

本体フラッシュへの書き込みは一切しません。電源を切れば純正に完全に戻ります。

### 必要なもの

- FAT32 でフォーマットした USB メモリ
- UART コンソールへの接続手段（下記）

### UART 接続

- コンソールは **本体底面・SIMスロット横の micro-USB 形状のポート**です（Air Terminal 3 の界隈情報＋本機で実測確認済み）。ただし USB デバイスとしては認識しません（Windows ではコード43になります）。中身は UART です
- 使うのは3本だけ。切断した micro-USB ケーブル等で取り出します
  - 黒（GND）→ GND
  - 白（D−）＝ 本体 TX → 相手の RX
  - 緑（D＋）＝ 本体 RX ← 相手の TX
  - **赤（VBUS）は絶対に接続しない**
- 相手は 3.3V TTL の USB-UART 変換、ESP32 のシリアルブリッジ等。**115200 bps / 8N1**
- なお純正FW起動後にこのコンソールへ出てくる `Login:` は工場出荷パスワードが必要で、OpenWrt 化には使いません（U-Boot を使うので不要）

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

5. `- generating board file -` の表示のあと Enter を押すとコンソールが開きます（ログイン方式。root パスワード設定後はそれが必要です）

## 恒久化（スティック無しブートと設定保存）

RAM ブートで動作を確認したら、イメージをモデム側に取り込んでスティック無しで起動できます。本体（IPQ 側）フラッシュへの書き込みはしません。

### 仕組み

- 純正モデム（SDX55）の rootfs には公式の更新機構 `/usr/lib/oppo/init_ipq_image2.sh` があります。モデム側の永続領域 `/data`（UBIFS）に `uImage-initramfs.itb` を置いて電源を入れ直すと、モデム自身が提示用 FAT ボリューム（マスターは `/usr/lib/oppo/ipqimage.bin`）をそのイメージで再構築し、検証して `/data` 側を消します
- つまり「`/data` に itb を置いて完全な電源断→再投入」だけでマスター差し替えが完結します。純正 itb を同じ経路で置けば純正への復元も同じ手順です
- モデムとのファイル転送には純正バイナリの `oatprsync`（モデム 169.254.10.2:20208）を使います。本リポジトリのイメージには依存ライブラリごと同梱済みです（`/usr/sbin/oatprsync`、`/usr/lib/oatp/`）
- **注意：oatprsync のアップロードはモデム側キャッシュに乗ります**。転送直後に電源を切ると「メタデータだけ commit されて中身が 0 バイト」のファイルが残ることがあります（実測）。必ずモデム側で `sync` を実行してから電源を切ってください（`oatprsync -e "sync"`）

### 設定の保存と復元

- 保存：`ckb01-save` が設定一式のアーカイブを作り、モデム側 `/data/ckb01-settings.tgz` にアップロードします（ローテーション＋モデム側 md5 照合＋sync 付き）
- 復元：起動時に `/etc/init.d/ckb01-settings` がモデム側アーカイブを取得して展開します。モデム側の oatprsyncd の起動はハートビートよりかなり遅いため、プローブは最大 80 回×3 秒をデタッチ実行し、進捗は `/tmp/ckb01-settings.log` に残します。取得できない場合は USB スティック上のアーカイブにフォールバックします

### 純正に戻す

純正の `uImage-initramfs.itb`（事前に退避しておくこと）を同じ手順で `/data` に置き、電源を入れ直すだけです。

## メモ

- 無線の校正データは純正のものを使っています。改造ファームの利用は自己責任で

## クレジット

CKB01 の OpenWrt 移植は下記の方々の成果の上に成り立っています。

- [musashino-build/openwrt](https://github.com/musashino-build/openwrt)（`devadd/ckb01` ブランチ）— 機種サポート本体
- [dangofactory](https://dangofactory.net) — Wi-Fi 有効化、ハートビート対策などの解析・実装
- [oldcat618/ckb01](https://github.com/oldcat618/ckb01) — 純正ダンプ、BDF
- [baiyunquan/SoftBank-Air-5-OpenWrt](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt) — PCIe MSI 問題の原因特定と修正（GICv2m 化）の A/B 検証

## ライセンス

OpenWrt 由来部分は GPL-2.0、本リポジトリのスクリプト類は MIT。
