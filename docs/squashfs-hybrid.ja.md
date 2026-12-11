# ハイブリッド OS: squashfs rootfs + tmpfs overlay (test3)

[English version](squashfs-hybrid.md)

ステータス: 実験ブランチ `test3`、未リリース。設計は
2026-12-11 のハイブリッド化調査の案Aに従う。squashfs を
itb に同梱し、preinit で pivot することで、起動時に
モデムへ新たな依存は生じない。

## 背景

現行イメージは rootfs 全体をカーネル initramfs として埋め込んでいる。
汎用 OpenWrt の `/init` はそれを tmpfs へコピーして
そこへ switch_root するため、約 40MB の OS ファイルが
稼働中ずっと追い出し不能な tmpfs shmem として残る
（root tmpfs の使用量は /opt/apps 含め約 56MB、
Shmem は 2026-12-11 実測で約 82MB）。

代わりに rootfs を squashfs の lower レイヤーにすれば、
定常状態の OS コストは圧縮イメージ
（既存の 8.1MB/32MB という成果物比率から約 10MB と推定）に
upper レイヤーへの書き込みと、追い出し可能なページキャッシュを
加えたものになる。見込まれる節約量は約 20-30MB
（推定値。実機で計測する）。

## ブートフロー

1. モデム/U-Boot が現行どおり FIT itb をロードする。カーネル
   initramfs は最小構成になる。pivot 用 `/init`、busybox+musl、
   そして `/rootfs.squashfs`（build.sh の pass 2 で
   `CONFIG_EXTERNAL_CPIO` 経由で組み込む）である。
2. `tools/initramfs-init` が `/overlay` に tmpfs をマウントし、
   squashfs イメージをそこへコピーして（switch_root の後始末で
   loop の裏付けファイルが unlink されないようにする）、
   `/rom` に読み取り専用で loop マウントし、
   overlay（lower=/rom、upper=/overlay/upper、
   work=/overlay/work）を `/newroot` にマウントし、/rom と /overlay を
   新しい root へ移動して、`/sbin/init` へ switch_root する。
3. `INITRAMFS=1` は export されたままなので、fstools の `mount_root` は
   現行イメージとまったく同じくスキップされる。procd の preinit、
   ハートビート起動、設定復元、アプリ起動は
   マージ済み root の中で変更なく実行される。

カーネルの前提条件はすでに組み込み済みである。`CONFIG_SQUASHFS=y`
（+XZ）、`CONFIG_OVERLAY_FS=y`、`CONFIG_BLK_DEV_LOOP=y`、
`CONFIG_TMPFS=y`。`CONFIG_DEVTMPFS` は設定**されていない**ため、
最小 initramfs には静的な `/dev/loop-control` と
`/dev/loop0-7` ノードが入り、pivot init が不足分を mknod する
（test3 の初回投入はこれらが無く再起動ループした）。
busybox には musl libc のほかに `libgcc_s.so.1` も必要である。
そのため `tools/mk_initramfs_list.py` は busybox の ELF
`DT_NEEDED` 依存閉包全体を同梱し、解決できないライブラリがあれば
ビルドを失敗させる（test3 の 2 回目の投入はまさにその欠落で、
pivot が始まる前に再起動ループした）。
予約メモリのレイアウトには手を入れていない
（NSS 16MB、wcnss 55MB。1.0.7 の 512MB 構成のまま）。

## 永続化モデル（変更なし）

overlay の upper は起動のたびに新しい tmpfs で、現行の
tmpfs root と同じ寿命である。永続化するものはすべて従来どおり
世代安全な設定アーカイブを経由する。

- 復元はアーカイブを `/` へ展開し、それが今度は
  upper レイヤーへ書き込まれる。パス、必須エントリのチェック、
  世代フォールバックは変更なし。
- `ckb01-save` はマージ済みビューから `etc/config`、認証情報、
  dropbear の鍵、`opt/apps` を、同じ除外条件
  （payload/cache/tmp）で tar する。`/rom` と `/overlay` は
  ファイルリストに入らないため、lower/upper の生ビューが
  混入することはない。
- 保存対象パス配下で lower レイヤーのファイルを削除すると
  upper に whiteout が作られる。tar はそれを `.wh.<name>` として
  アーカイブし、復元はそれを upper に再生成する。そこで overlay は
  再び whiteout として解釈する。許容範囲であり、シミュレーションで
  検証済み。
- `/opt/apps` は upper に置かれ、現行どおり起動のたびに
  アーカイブから復元される。大きな payload はモデムの /data に残る。

## 失敗モードとロールバック

- pivot の失敗（マウントエラー）では root もハートビートも
  無い状態になる。モデムが約 35s で電源を切り、本体は
  このイメージで再起動ループする。復旧は既存の経路
  （oatp/UART/USB スティックによる前回の正常イメージの
  再書き込み。docs/recovery.md）を使う。
  投入は、その経路が用意でき、ユーザーが在宅しているときだけ行う。
- ロールバック先: 稼働中の 1.0.7 itb（モデム側コピー
  `uImage-test2.itb` / `uImage-good-106.itb` も存在する）。
- 設定アーカイブの互換性は設計上双方向である。
  ハイブリッドイメージで保存したアーカイブは 1.0.7 で復元でき、
  その逆も可能（パス/レイアウトが同一）。投入ゲートで検証する。

## 投入ゲート（stage 2）

1. ブートが SSH に到達する。再起動ループが無い（uptime が進む）。
2. `mhi_swip0` が上がり、ハートビートが正常で、Wi-Fi 両バンドが使える。
3. MemTotal が約 413MB のまま変わらない。全アプリ起動状態で
   1.0.7 ベースラインに対する MemAvailable の増加を計測する
   （目標 +20MB 以上）。
4. `/` が overlay、`/rom` が squashfs 読み取り専用、`/overlay` が tmpfs。
   Shmem がおおよそ OS ファイルサイズ分だけ減る。
5. 設定の往復: UCI 値を変更し、ckb01-save し、
   再起動して、値が復元される。アーカイブの世代と MD5 が正常。
6. 全アプリが自動起動する（AirPlay/Soloist/relay/watchdog）。
   オーディオチェーンが動作し、OpenVPN/WireGuard が上がる。
7. ロールバック訓練を行うか、少なくとも投入前にモデム上に
   ロールバックイメージが存在することを確認する。
