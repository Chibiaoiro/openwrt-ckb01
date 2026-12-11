# CHANGELOG

## 1.0.8（2026-12-12、v1.0.8）

512MB 機でメモリをどう稼ぐか、という一連の取り組みの集大成です。
1.0.7 で Wi-Fi 予約メモリの過剰確保を直して MemTotal を
約 41.9MB 増やし、設定保存を世代安全化し、zram と軽量化で
土台を整えたうえで、今回は OS 本体そのものを圧縮しました。

- OS 本体の squashfs 圧縮化（ハイブリッド構成）
  - 最小 initramfs（pivot スクリプト＋busybox＋
    `rootfs.squashfs`）から、squashfs を読み取り専用 lower、
    tmpfs を upper とする overlay へ pivot して起動。
    以後の起動・設定復元・アプリ起動は従来通り
  - 実機で MemAvailable が約 38MB 増加
    （約 97MB→約 135MB、MemTotal 413,012kB は不変）を確認。
    設定の保存・復元往復テストと全アプリ自動起動も検証済み
  - 実装時の教訓は docs/squashfs-hybrid.md に記録：
    devtmpfs 無効のため loop ノードは静的配置＋mknod 二重化、
    busybox の依存閉包（libgcc_s.so.1）同梱と
    ビルド時未解決チェック、squashfs は `-nopad` だと
    サイズが 512 の倍数でなく loop マウントに弾かれるため
    パディング必須
- ドキュメント整備
  - docs/persistence.md：世代安全な保存の説明、
    アプリ容量の目安、大きなアプリの squashfs
    イメージ分離方式（49MB 級が 17MB イメージになる実測例）
  - README：`/opt/apps` 実例として esp32-uart-a2dp へのリンク
- イメージ内 `/etc/ckb01-release` のスタンプは
  「1.0.7 candidate」表記のまま。実機検証済みの
  バイナリをそのまま公開している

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
