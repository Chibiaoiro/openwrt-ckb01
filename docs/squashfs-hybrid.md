# OS 圧縮化（squashfs + overlay pivot）

1.0.8 で入った、OS 本体を squashfs で圧縮して起動する仕組みを
まとめます。512MB 機でメモリを稼ぐ取り組みの最後のピースで、
実機では MemAvailable が約 38MB 増えました
（約 97MB→約 135MB、MemTotal 413,012kB は不変）。
ブート全体の流れは [architecture.md](architecture.md)、
設定の保存・復元は [persistence.md](persistence.md) を
参照してください。

## なぜ圧縮するのか

従来のイメージは rootfs 全体をカーネル initramfs として
埋め込んでいました。汎用 OpenWrt の `/init` はそれを tmpfs へ
コピーして switch_root するため、約 40MB の OS ファイルが
稼働中ずっと追い出し不能な tmpfs shmem として残ります
（root tmpfs の使用量は `/opt/apps` 含め約 56MB、
Shmem は 2026-12-11 実測で約 82MB）。

rootfs を squashfs の読み取り専用 lower レイヤーにすれば、
定常状態の OS コストは圧縮イメージ（xz 圧縮で約 10MB）に
upper レイヤーへの書き込みと、追い出し可能なページキャッシュを
加えたものになります。変更したファイルだけが RAM に乗る、
ということです。

## ブートの流れ

1. モデム/U-Boot が従来どおり FIT itb を読み込みます。
   カーネル initramfs は最小構成で、pivot 用 `/init`、
   busybox+musl、そして `/rootfs.squashfs` だけが入っています
   （build.sh の pass 2 で `CONFIG_EXTERNAL_CPIO` 経由で組み込み）
2. `tools/initramfs-init` が `/overlay` に tmpfs をマウントし、
   squashfs イメージをそこへコピーして（switch_root の後始末で
   loop の裏付けファイルが消えないようにするため）、
   `/rom` に読み取り専用で loop マウントします。続いて
   overlay（lower=`/rom`、upper=`/overlay/upper`、
   work=`/overlay/work`）を `/newroot` にマウントし、
   `/rom` と `/overlay` を新しい root へ移動して、
   `/sbin/init` へ switch_root します
3. `INITRAMFS=1` は export されたままなので、fstools の
   `mount_root` は従来イメージと同じくスキップされます。
   procd の preinit、ハートビート起動、設定復元、アプリ起動は
   マージ済み root の中で変更なく実行されます

squashfs を itb に同梱する方式にしたのは、起動時にモデムへ
新たな依存を生じさせないためです。カーネルの前提条件
（`CONFIG_SQUASHFS=y` +XZ、`CONFIG_OVERLAY_FS=y`、
`CONFIG_BLK_DEV_LOOP=y`、`CONFIG_TMPFS=y`）はすでに
組み込み済みでした。予約メモリのレイアウトにも手を入れて
いません（NSS 16MB、wcnss 55MB。1.0.7 の 512MB 構成のままです）。

## 永続化モデルは変わりません

overlay の upper は起動のたびに新しい tmpfs で、従来の
tmpfs root と同じ寿命です。永続化するものはすべて従来どおり
世代安全な設定アーカイブを経由します。

- 復元はアーカイブを `/` へ展開し、それが今度は upper
  レイヤーへ書き込まれます。パス、必須エントリのチェック、
  世代フォールバックは変更ありません
- `ckb01-save` はマージ済みビューから `etc/config`、認証情報、
  dropbear の鍵、`opt/apps` を、同じ除外条件
  （payload/cache/tmp）で tar します。`/rom` と `/overlay` は
  ファイルリストに入らないため、lower/upper の生ビューが
  混入することはありません
- 保存対象パス配下で lower レイヤーのファイルを削除すると
  upper に whiteout が作られます。tar はそれを `.wh.<name>` として
  アーカイブし、復元はそれを upper に再生成して、overlay が
  再び whiteout として解釈します
- `/opt/apps` は upper に置かれ、従来どおり起動のたびに
  アーカイブから復元されます。大きな payload はモデムの
  `/data` に残ります（[persistence.md](persistence.md) の分離方式）

設定アーカイブの互換性は双方向です。ハイブリッドイメージで
保存したアーカイブは 1.0.7 で復元でき、その逆も可能です
（パス/レイアウトが同一のため）。実機ではマーカーの
保存→再起動→復元の往復テストと、全アプリの自動起動を
確認しています（2026-12-12）。

## 実装時の教訓（再起動ループ3回）

この仕組みは、実機投入で3回再起動ループを踏んでいます。
いずれも pivot の前提が1つずつ欠けていたもので、
同じ轍を踏まないよう記録しておきます。

- **loop デバイスノードが無い**：`CONFIG_DEVTMPFS` が
  設定されていないため、最小 initramfs の `/dev` には
  console と null しかありませんでした。squashfs の
  loop マウントができず pivot が失敗します。対策は、
  静的な `/dev/loop-control` と `/dev/loop0-7` ノードを
  cpio に入れ、pivot init が不足分を mknod する二重化です
- **busybox の依存ライブラリ漏れ**：busybox には musl libc の
  ほかに `libgcc_s.so.1` が必要でした。同梱漏れだと
  `/init` 自体が実行できず、pivot が始まる前に死にます。
  `tools/mk_initramfs_list.py` は busybox の ELF `DT_NEEDED`
  依存閉包全体を同梱し、解決できないライブラリがあれば
  ビルドを失敗させるようにしました
- **squashfs サイズの非整列**：`mksquashfs4 -nopad` で作った
  イメージはサイズが 512 の倍数でなく（400 バイト超過）、
  loop デバイス容量に切り捨てられた結果、カーネルの
  squashfs が `bytes_used` 超過としてマウントを弾きました
  （Invalid argument）。`-nopad` を外して 4096 境界へ
  パディングするのが正解で、ビルド時にサイズ整列も
  チェックしています。OpenWrt 標準の `-nopad` は MTD
  パーティション前提で、通常ファイルの loop マウントには
  不適でした

## 失敗モードとロールバック

> ## ⚠ 注意：pivot に失敗すると再起動ループになります
>
> マウントエラーで pivot に失敗すると、root もハートビートも
> 無い状態になります。モデムが約 35 秒で電源を切り、本体は
> そのイメージで再起動ループします。復旧は既存の経路
> （oatp/UART/USB スティックによる前回の正常イメージの
> 再書き込み。[recovery.md](recovery.md)）を使ってください。
> 新しいイメージの投入は、その経路が用意でき、
> 在宅しているときだけ行うのが安全です。

ロールバック先は前回の正常イメージです。モデム側に控え
（例：`uImage-107.itb`）を置いておくと、UART/USB スティック
経由の復旧が速くなります。

## 投入時の確認項目

新しいイメージを投入したら、以下を確認してください。

1. ブートが SSH に到達し、再起動ループが無い（uptime が進む）
2. `mhi_swip0` が上がり、Wi-Fi 両バンドが使える
3. MemTotal が約 413MB のまま変わらず、MemAvailable が
   従来比で増えている
4. `/` が overlay、`/rom` が squashfs 読み取り専用、
   `/overlay` が tmpfs になっている
5. 設定の往復：値を変更して `ckb01-save` し、再起動して
   値が復元される。アーカイブの世代と MD5 が正常
6. 全アプリが自動起動し、OpenVPN/WireGuard が上がる
