# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01 / IPQ8072A）向けの OpenWrt ビルド一式。
GitHub Actions で USBブート用 initramfs イメージがビルドできます。

## ⚠ 現状（2026-12-04）

**これは試験的なプロジェクトです。** 完成品ではありません。

- **起動はします。でも安定しません。**
- 電源投入から **約2.5〜3分で、モデム（SDX55）側の監視に強制リブートされて純正FWに戻ります**。ハートビート用デーモンは同梱していますが、現行ビルドではモデム側のサービスが一切応答せず、`heartbeat ok` を一度も確認できていません
- つまり今のところ「起動してちょっと触れる」段階で、実用にはなりません。原因は調査中（MHI自体は全チャネル RUNNING まで行くのに、モデム側が1バイトも消費しない状態）
- `heartbeat ok` が出た事例は、dangofactory氏の qosmio 6.6 NSS ビルドでのみ確認されています。その環境の再現ビルドも試作中

## 🙏 直せそうな方、お願いします

この強制リブート問題が目下の全ブロッカーです。

- MHI は全チャネル RUNNING まで到達するのに、モデム（SDX55）側のサービスがどのチャネルのデータも一切受け取らない、という状態で詰まっています
- 心当たりのある方、モデム側サービスの起動条件や SDX55 の内部仕様に詳しい方、**Issue・PR・情報提供なんでも歓迎**です
- X55 側の rootfs ダンプなど、解析素材をお持ちの方がいたら特に助かります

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

- 約2.5〜3分で強制リブートされます（上記「現状」参照）。腰を据えた作業はまだできません
- 5G/4G のデータ通信は動きません（モデムのデータパスが未再現）。AP / ルーター用途向けです
- 恒久化（モデム側ディスクへのイメージ書き込み）は未検証です。現行ビルドではそのディスク自体が見えていません
- 無線の校正データは純正のものを使っています。改造ファームの利用は自己責任で

## クレジット

CKB01 の OpenWrt 移植は下記の方々の成果の上に成り立っています。

- [musashino-build/openwrt](https://github.com/musashino-build/openwrt)（`devadd/ckb01` ブランチ）— 機種サポート本体
- [dangofactory](https://dangofactory.net) — Wi-Fi 有効化、ハートビート対策などの解析・実装
- [oldcat618/ckb01](https://github.com/oldcat618/ckb01) — 純正ダンプ、BDF

## ライセンス

OpenWrt 由来部分は GPL-2.0、本リポジトリのスクリプト類は MIT。
