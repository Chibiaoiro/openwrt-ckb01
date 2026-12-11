# CHANGELOG

## 1.0.7（2026-12-11、v1.0.7）

- Wi-Fi 予約メモリを 512MB 機向け構成に修正
  （wcnss 95MB→55MB、tzapp 2MB→1MB、NSS 16MB は不変、
  `qcom,ath11k-fw-memory-mode = <1>` を追加）。
  実機で MemTotal が約 41.9MB 増加（370,984kB→412,884kB）を確認
- 設定保存（ckb01-save）の世代安全化
  - 圧縮失敗を握り潰さず、失敗時は保存を中止して
    前世代アーカイブを保持する
  - 完全性チェック（gzip -t）と MD5 サイドカーを
    通ったものだけを世代回転する（3 世代保持）
  - アーカイブのサイズ上限と、大きなペイロードの
    除外規則を追加
  - 復元側も世代フォールバックを強化
- strongSwan/IKEv2 と kmod-ipsec を削除（軽量化）
- cp210x ドライバを焼き込み
- OpenVPN（mbedTLS 版）と WireGuard は継続同梱
- zram swap は継続同梱（320MB / lzo-rle を
  uci-defaults で既定に焼き込み。初期化順序の都合で
  設定アーカイブ側の UCI 値が届かない問題を回避）
- イメージ内 `/etc/ckb01-release` のスタンプは
  「1.0.7 candidate」表記。実機検証済みのバイナリを
  そのまま公開している

## 1.0.6（2026-12-07、タグ無し）

- zram swap（kmod-zram + zram-swap、swappiness 100）を追加
- strongSwan IKEv2 一式を追加（1.0.7 で削除）

## 1.0.5（2026-12-07、タグ無し）

- 軽量化：セルラー系・vnstat2・ddns・watchcat・iperf3 を削除
- kmod-tun + OpenVPN、ipsec + strongSwan を追加
- uhttpd の listen_https 8443 を既定に焼き込み
- respin：openvpn-openssl → openvpn-mbedtls
  （システム OpenSSL 約 4.8MB を削減）

## 1.0.4（2026-12-06、タグ無し）

- ckb01-autosave の時計ゲート：NTP 同期前（時計が
  2025 年未満）は変更チェックを行わず、保存連発を修正

## 1.0.3（2026-12-06、v1.0.3）

- 復元後にネットワーク再起動＋dnsmasq
  stop-wait-start で WAN/DHCP 起動レースを修正

## 1.0.2（2026-12-06、v1.0.2）

- 復元後の dnsmasq 再起動で DHCP 起動レースを修正

## 1.0.0（2026-12-06、v1.0.0）

- 初回リリース。LAN 静的設定、アプリ永続化
  （/opt/apps）、heartbeat 静音化。MSI 修正（GICv2m）・
  Wi-Fi・スティック無しブート基盤
