# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01 / IPQ8072A）向けの OpenWrt ビルド一式。
GitHub Actions で USBブート用 initramfs イメージがビルドできます。

## 現状（2026-12-05）

**試験的なプロジェクトですが、安定動作まで到達しました。**

- **2026-12-05、実機で安定動作を確認**：`heartbeat ok` が 9 秒間隔で流れ続け、66 回連続成功・10 分以上再起動なし（それ以前のビルドは全て電源投入から約1〜4分でモデム側監視に強制リブートされていました）
- 強制リブートの根本原因は **PCIe の MSI 配送**でした。モデム（SDX55）が DMA で書く完了イベントの一部が、PCIe コントローラ内蔵の MSI コントローラ（DWC）に捕捉されず、MHI チャンネルが全て RUNNING でもモデム側サービスが一切応答しない状態になっていました
- 修正は DTS で PCIe0 の `msi-parent` を DWC 内蔵から SoC の **GICv2m** に切り替えることです（`patches/0997-ckb01-dts-msi-gicv2m.patch`）。この原因特定と A/B 検証は [baiyunquan](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt) 氏によるもので、[Issue #1](https://github.com/Chibiaoiro/openwrt-ckb01/issues/1) で共有していただきました
- モデム側は完全な純正状態のままです（ウォッチドッグや service_daemon の改変なし）。ハートビートが実際に流れれば、純正の監視でも落ちないことを確認しました
- 併せて、MHI のチャンネル構成を純正準拠の qcom v1 セットへの切り替え（`patches/0995-mhi.patch`）、MHI の runtime PM 無効化（`patches/0996-...patch`）、ハートビート用デーモンの修正版（応答側の peer 設定・タイムアウト付き接続）も取り込んでいます

## 残っている課題

- **恒久化は未検証**：現行ビルドではモデム側ディスク（純正FWの置き場所）が見えていないため、USB ブートなしで起動する構成はまだ作れていません
- **5G/4G のデータ通信は動きません**（モデムのデータパスが未再現）。AP / ルーター用途向けです
- 純正で使われていた eSIM プロファイルの OpenWrt 上での扱いは未確認です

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

5. `- generating board file -` の表示のあと Enter を押せば root シェル（パスワードなし）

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
