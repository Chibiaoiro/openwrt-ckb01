# CHANGELOG

## 1.0.9（2026-12-13）

ビルド基盤・安全性・検証基盤の改善一式。実機の起動経路と永続化
方式そのものへの変更はありません（復元時ネットワーク再起動の
条件分岐のみ動作が変わります）。実機投入・全ゲート確認済み。

- `ckb01-save`: 除外リストに `opt/apps/*/state/cache` を追加。
  Soloist のキャッシュ（`state/cache`、実測 7.5 MB）が従来の
  `opt/apps/*/cache` glob に当たらず、設定アーカイブが 8 MB 上限を
  超えて保存が拒否される問題を修正

### ビルド（build.sh / VERSION）

- 版スタンプを実際に埋め込むようにしました。新規 `VERSION`
  ファイル（現在 `1.0.9`）が版の単一の出所で、`build.sh` が
  ステージングされた overlay の `/etc/ckb01-release` 1行目・2行目を
  版＋ビルド日＋ベース PIN で置換します。`CKB01_RELEASE` で単発
  ビルドの版上書き、`CKB01_RELEASE_OFFICIAL=1` で「release build」
  表記（未指定時は「candidate, unreleased build」）。従来は
  テンプレートがそのまま同梱され、1.0.8 でも「1.0.7 candidate」
  表記のままでした。版文字列は英数字と `._+-` のみに検証します
- Wi-Fi BDF の取得時検証: oldcat618/ckb01 の `ckb01-ipq8074.7z` の
  SHA256（`92c399ae54353929c77bfa601d75432013dc4092abd529e5855cd9e6845fee5d`、
  2026-12-12 時点）を `BDF_SHA256` に固定し、`sha256sum -c` で照合。
  不一致時はビルドを中止します（上流が更新した場合は `build.sh` の
  ハッシュ更新が必要）
- 再実行時の冪等性を修正: MSI パッチ（0997）の `git apply` の前に
  DTS を PIN 版へ戻すようにしました。従来は2回目の実行で
  「already applied」により失敗していました（`apply_wifi.py` の
  DTS 編集は毎回再適用されるため影響なし）
- 必須ツール（git / curl / 7z / python3）の事前チェックを追加
  （不足時は apt の入手ヒント付きで即終了）
- pass2 用 rootfs ディレクトリの探索を厳格化: glob の一致が
  ちょうど1件でない場合は件数と候補を出して終了します
- 成果物ディレクトリ `out/` に `SHA256SUMS`（itb、本体があれば
  sysupgrade の SHA256）と `ckb01-release.txt`（版スタンプ）を
  同梱するようになりました
- `files/etc/ckb01-release` テンプレートを更新: 1行目を
  `1.0.9 (candidate, unreleased)` に、Base 欄に行末へ
  squashfs-hybrid OS（1.0.8）の明記を追加

### 実機スクリプト

- `files/etc/init.d/ckb01-settings`
  - アーカイブ内の絶対パス／親ディレクトリ参照（`..`）入り
    エントリを、展開（`tar -xzf -C /`、root）前に拒否するよう
    になりました（必須エントリ確認と同箇所で検証し、ログを残します）
  - ネットワーク / dnsmasq の再起動は、実際にアーカイブを復元
    できたとき（モデム側のいずれかの世代、またはスティック側で
    展開に成功したとき）だけ行うようにしました。復元が無かった
    起動時はイメージ同梱の設定でそのまま起動し、無条件の
    ネットワーク再起動と dnsmasq の stop-wait-start を省略します
    （復元側の変数 `restored` で判定）
- `files/etc/init.d/ckb01-apps`: 設定復元完了（done フラグ）を
  待つ上限を40回×3秒（約120秒）から100回×3秒（約300秒）に延長。
  設定復元のモデムプローブ上限（80回×3秒＝約240秒＋世代の
  ダウンロード時間）より長くし、モデム応答が遅い起動でも
  アプリ自動起動を取りこぼさないようにしました
- `files/usr/sbin/ckb01-save`
  - シグナル処理を修正: cleanup を関数化して EXIT トラップにし、
    INT 時は `exit 130`、TERM 時は `exit 143` で終了するよう
    にしました。従来は INT/TERM のトラップ後もスクリプトが
    処理を再開し得る形でした（ロック解放と一時ファイル削除は
    EXIT 側で行われます）
  - 存在しない社内文書（hybrid-minimal README）への参照を
    `docs/persistence.md` に差し替え（コメントとサイズ上限超過時の
    利用者向けstderrメッセージ）

### ハートビートデーモン（package/ckb01-heartbeat/src/ckb01-hb.c）

- 送信間隔の管理を壁時計（`time()`）から単調時計
  （`msec_now()` / `CLOCK_MONOTONIC`）に変更。起動直後の1970年
  クロックや NTP 同期時の時刻ジャンプで間隔が伸び縮みせず、
  モデム側ウォッチドッグ（約35秒）に対する余裕が安定します
- 応答側 `serve_one()`: 107バイト返信の `send()` を完了まで
  ループするよう変更（一回の `send()` が部分書き込みの場合にも
  全量を送ります。EINTR はリトライ）
- `--dump-req`: `snprintf()` の戻り値（切り詰め／負値）を検証し、
  バッファ超過時にエラー終了するよう変更（`send_heartbeat()`
  側の既存ガードと同等化）

### Python ツール（tools/）

- `mkboard.py`: 引数チェック（usage＋終了コード2）、ファイル
  読み取りのコンテキストマネージャ化を追加。default の
  `bdwlan.bin` のサイズ検証を追加し、想定サイズ（128KiB）で
  ない場合は黙って梱包せずエラーで終了します（従来は番号付き
  ファイルだけサイズ検証があり、実際に使われる default が
  無検証でした）。番号付き BDF が1件も無い場合は警告を出しつつ
  default のみで梱包します。`bdwlan.bin` 欠落時のエラーも明示化
- `apply_wifi.py`: 引数パースを関数化し、引数不足時は usage を
  出して終了コード2にしました（従来は `IndexError`）。既存
  パッケージがある場合にも `board-2.bin` を毎回照合し、内容が
  変わっていれば更新するよう修正（従来は初回に梱包した BDF が
  固定され続け、新しい BDF を渡しても反映されませんでした。
  dry-run 時は更新予定であることのみ表示します）
- `mk_initramfs_list.py`: 引数チェック（usage）を追加。
  musl ローダ名（`/lib/ld-musl-aarch64.so.1`）のハードコードを
  廃止し、rootfs の `/lib/ld-musl-*.so.1` から導出するよう
  変更（複数ある場合は警告、1件も無い場合はビルド失敗。
  アーキテクチャが変わっても起動不能なイメージを作らずに
  済みます）

### テスト（tests/、新規）

- `tests/test_tools.py` を追加（標準ライブラリのみ、実機・
  OpenWrt ツリー・ネットワーク不要）。合成した ELF / BDF /
  OpenWrt 風ツリーで検証します: mkboard の梱包形式（マジック・
  IE 構造・各エントリの内容、サイズ不正・欠落の拒否）、
  apply_wifi の全ステップ適用・冪等性・board-2.bin 更新・
  dry-run の無変更、mk_initramfs_list の DT_NEEDED ライブラリ
  閉包・未解決時の失敗・ローダ名導出・欠落時の失敗。計14ケース
- 実行: `python3 -m unittest discover -s tests`

### CI / リポジトリ衛生

- `.github/workflows/build.yml`
  - トリガーに `push` / `pull_request` を追加し、`lint` ジョブ
    （`bash -n build.sh`、対象スクリプト10本への `sh -n`、
    `py_compile`、heartbeat の `gcc -fsyntax-only -Wall -Wextra`、
    単体テスト）を新設。手動ビルド（`workflow_dispatch`）は
    lint 通過後にのみ実行します（従来は手動実行のみで、構文
    ミス等は長いビルドの途中でしか分かりませんでした）
  - `jlumbroso/free-disk-space@main`（浮動ブランチ）を
    `lumbroso-commons/free-disk-space@<コミットSHA>` に固定。
    同アクションは組織へ移転しており、現在の main は 1.0.8
    ビルド時（`@main` 解決時）から変化しています
  - `permissions: contents: read` を追加（最小権限）。
    同一 ref の手動ビルド再実行時のみ旧実行をキャンセルする
    `concurrency` を追加（push の lint 実行が手動ビルドを
    キャンセルしないようイベント名をグループキーに含みます）
- `.github/dependabot.yml` を新規追加（github-actions を週次更新）
- `.gitignore` を拡張: 従来の `/openwrt/ /work/ /out/` に加え、
  ファームウェア成果物・ダンプ（`*.itb` / `*.img` / `*.7z` /
  `*.sqfs`）、設定アーカイブ（`ckb01-settings.tgz*` / `*.tgz`。
  `/etc/shadow` とホスト秘密鍵を含むため誤コミット防止）、
  `__pycache__/` 等、生成された `board-2.bin` を無視します
- `SECURITY.md` を新規追加: 設定アーカイブが秘密情報を含むこと、
  公開チャネルへアップロードしないこと、漏洩時の鍵ローテーション
  手順、脆弱性報告時の注意を明記

### ドキュメント

- `README.md`: 「最新リリース」の版スタンプ注記を更新
  （1.0.8 公開アーティファクトは従来通り。現在のツリーの
  ビルドには `VERSION` の版がスタンプされる旨）、ビルド節に
  必要ツール・成果物・単体テストの実行方法を追記
- `docs/persistence.md`: 実装と食い違っていた記述を修正。
  復元優先順位に `.bak2` / `.new` が欠けていたのを5段階に是正
  し、MD5 サイドカー照合・パス検証の説明を追加。保存時検証を
  「`gzip -t`」から実装通りの全件読み直し＋必須エントリ確認に
  修正。容量の目安の「ステージングコピー」記述を1.0.7以降の
  直接 tar 方式に修正。自動保存の除外（payload/cache/tmp）の
  明記、ネットワーク再起動が復元成功時のみである旨を追記
- `docs/development.md`: 2026-12-06 で止まっていた時系列に
  1.0.5 / 1.0.6（2026-12-07）、1.0.7（2026-12-10〜11）、
  1.0.8（2026-12-12）を CHANGELOG.md の内容から追記
- `README.md`: 書き直しコピー版（`docs-rewritten-copy/`）の構成を
  取り込み、機能表・リリース情報（1.0.8 と 1.0.9 候補の分離）・
  配線図・クイックスタート手順に再構成。併せてコピー版の誤り
  （`oatprsync` のコマンド例が実バイナリの usage と不一致）を
  修正し、トラブルシューティング表・GitHub Actions 経路・
  アップグレード/ロールバック注記を維持してマージしました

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
