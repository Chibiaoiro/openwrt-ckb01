# openwrt-ckb01

SoftBank Air Terminal 5（OPPO CKB01 / IPQ8072A）向けの OpenWrt ビルド一式。
GitHub Actions で USBブート用 initramfs イメージがビルドできます。

## ビルド

**GitHub Actions**: Actions タブ → `build` → Run workflow。完了後、Artifacts から `uImage-initramfs.itb` をダウンロード。

**ローカル**:
```sh
./build.sh
```

## 使い方（USBブート）

1. USBメモリ（FAT32）に `uImage-initramfs.itb` を置く ※ファイル名はこの通り正確に
2. UART（115200 8N1 / 3.3V）で U-Boot に入り、`usb start` → `bootipq_usb`
3. RAM上で OpenWrt が起動する。本体フラッシュには書き込まないので、USBを抜いて再起動すれば純正に戻る

## メモ

- 5G/4G のデータ通信は動きません（モデムのデータパスが未再現）。AP / ルーター用途向けです
- ハートビート維持デーモン同梱（無いと約60秒で再起動します）
- 恒久化したい場合はモデム側ディスクのイメージ差し替え。事前に `dd` でフルバックアップ推奨。SPIフラッシュには触らないこと
- 無線の校正データは純正のものを使っています。改造ファームの利用は自己責任で

## クレジット

CKB01 の OpenWrt 移植は下記の方々の成果の上に成り立っています。

- [musashino-build/openwrt](https://github.com/musashino-build/openwrt)（`devadd/ckb01` ブランチ）— 機種サポート本体
- [dangofactory](https://dangofactory.net) — Wi-Fi 有効化、ハートビート対策などの解析・実装
- [oldcat618/ckb01](https://github.com/oldcat618/ckb01) — 純正ダンプ、BDF

## ライセンス

OpenWrt 由来部分は GPL-2.0、本リポジトリのスクリプト類は MIT。
