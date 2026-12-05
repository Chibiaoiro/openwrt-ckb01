# CKB01 の Wi-Fi（ath11k）有効化 — 実装内容と根拠

最終更新: 2026-11-14
状態: **パッチ一式を準備済み（ツリーへの適用はビルド完了後）**
適用スクリプト: `tools/apply_wifi.py`（`--dry-run` で全ステップ確認済み）
関連: [PLAN.md](../PLAN.md) §P2 / [BUILD_VM.md](../BUILD_VM.md)

---

## 0. 結論（3点セット）

| # | 変更 | 根拠 |
|---|---|---|
| 1 | SPI フラッシュを `qcom,smem-part` → **固定11パーティション**に変更 | 純正ブートログが `11 ofpart partitions`。smem-part は NAND 用で、しかも 4K セクタ NOR では**必ず失敗する**（`qcomsmempart.c` が明示的に `-EINVAL`） |
| 2 | `&wifi { status = "okay"; }` を追加 | 6.18 の `0121-arm64-dts-ipq8074-Add-WLAN-node.patch` が `wifi@c0000000` を定義済み。デバイス側で有効化するだけ |
| 3 | BDF を `board-2.bin` に変換して `ipq-wifi-oppo_ckb01` として搭載 | ath11k は生 `bdwlan.bXXX` を読まない。`board-2.bin` は `QCA-ATH11K-BRD` + TLV（`core.c` / `hw.h` で確認） |

caldata は**同梱不要**。OpenWrt の hotplug `11-ath11k-caldata` が起動時に
`0:ART` から 0x1000 / 0x20000 を切り出して `cal-ahb-c000000.wifi.bin` を作る。
（純正 `read_caldata_to_fs.sh` の ap-hk* 分岐と同じ値。）

## 1. SPI パーティション（純正実測）

```
m25p80 spi32766.0: gd25lq32 (4096 Kbytes)
11 ofpart partitions found on MTD device spi32766.0:
  0x000000-0x040000  0:SBL1      0x040000-0x050000  0:MIBIB
  0x050000-0x1b0000  0:QSEE      0x1b0000-0x1c0000  0:DEVCFG
  0x1c0000-0x1e0000  0:RPM       0x1e0000-0x1f0000  0:CDT
  0x1f0000-0x200000  0:APPSBLENV 0x200000-0x2a0000  0:APPSBL
  0x2a0000-0x2e0000  0:ART       0x2e0000-0x2f0000  0:OEM
  0x2f0000-0x310000  0:CRASH
```

- 純正は **ofpart（DTの固定パーティション）**。`qcom,smem-part` は NAND（27個）側の話。
- `qcomsmempart.c` は `CONFIG_MTD_SPI_NOR_USE_4K_SECTORS` かつ NORFLASH のとき
  `SMEM partition parser is incompatible with 4K sectors` で失敗する。
  OpenWrt は 4K セクタを有効にしているので、**現状の DTS では 0:ART が存在しない**。
- これが無いと caldata が取れず、Wi-Fi は起動しない。

## 2. caldata（純正スクリプトと実機ダンプで確認）

純正 `lib/read_caldata_to_fs.sh` の `ap-hk*` 分岐:

```sh
HK_BD_FILENAME=/lib/firmware/IPQ8074/bdwlan.bin
dd if=${mtdblock} of=${apdk}/wifi1.caldata bs=1 count=12064 skip=208896
FILESIZE=$(stat -Lc%s "$HK_BD_FILENAME")   # BDF と同じ 131072
dd if=${mtdblock} of=${apdk}/IPQ8074/caldata.bin bs=1 count=$FILESIZE skip=4096
```

実機の SPI ダンプ `GD25LQ32C(1.8v)air5ok.BIN` でも、`0x2a1000` から
**BDF 形式の 128KB ブロブ**が確認できた（非FF 130,589 バイト＝個体校正入り）。

- ath11k のロード順（`qmi.c`）: `cal-ahb-<dev>.bin` → 無ければ `caldata.bin`。
  どちらも無いと `qmi failed to load CAL data file` で失敗（ftmモードを除く）。
- `eeprom_caldata` が真ならホスト側 caldata は不要だが、**偽でも hotplug が作る**ので両対応。
- MAC のパッチは初期段階では不要（ART の caldata に純正 MAC が入っている）。

## 3. ファームウェアのパス（実測・重要）

6.18 のドライバを読むと、**2つの別経路**がある。

| 何 | 誰が読む | パス | 実体 |
|---|---|---|---|
| Q6/M3 ファーム | `qcom_q6v5_wcss`（remoteproc） | `/lib/firmware/IPQ8074/q6_fw.mdt` と `m3_fw.mdt` | linux-firmware の PIL分割（`ath11k-firmware-ipq8074` がここへ入れる） |
| BDF | ath11k | `/lib/firmware/ath11k/IPQ8074/hw2.0/board-2.bin` | `ckb01-wifi` パッケージ（本パッチ） |
| caldata | ath11k | 同ディレクトリの `cal-ahb-c000000.wifi.bin` | hotplug が `0:ART` から生成 |

根拠:
- `ipq8074.dtsi`: `firmware-name = "IPQ8074/q6_fw.mdt", "IPQ8074/m3_fw.mdt";`（remoteproc）
- `ath11k/hw.h`: `ATH11K_FW_DIR "ath11k"`、`core.c`: `.dir = "IPQ8074/hw2.0"`
- ビルド済み `ath11k.ko` の文字列にも `IPQ8074/hw2.0` を確認

**注意**: `ath11k-firmware-ipq8074` は `/lib/firmware/IPQ8074/` に入れるが、これは remoteproc 用で正しい。
ath11k 用の board-2.bin は `ath11k/IPQ8074/hw2.0/` に**別途**置く必要がある（ipq-wifi の役割）。

### BDF の入れ方（`ckb01-wifi` パッケージ）

`ipq-wifi` を使う方法は今回うまくいかなかった:

- `ipq-wifi` のソースは `qca-wireless` の tar 玉で、パッケージ直下の board ファイルは
  `$(PKG_BUILD_DIR)` に現れない。汎用の `install-overlay` は
  `$(wildcard $(PKG_BUILD_DIR)/board-$(1).*)` を見るので空振りする。
- 専用の `install-overlay` や `Build/Prepare` を後から足しても、このツリーでは
  パッケージ pack 時に採用されなかった（overlay ディレクトリが空のまま）。

そこでデバイス専用の小さなパッケージを追加した:

```
package/firmware/ckb01-wifi/
├── Makefile
└── files/board-2.bin        (2,098,160B)
```

```make
define Package/ckb01-wifi/install
	$(INSTALL_DIR) $(1)/lib/firmware/ath11k/IPQ8074/hw2.0
	$(INSTALL_DATA) ./files/board-2.bin $(1)/lib/firmware/ath11k/IPQ8074/hw2.0/board-2.bin
endef
```

`DEVICE_PACKAGES` に `ckb01-wifi` を追加し、`make defconfig` で
`CONFIG_PACKAGE_ckb01-wifi=y` が入る。

## 4. BDF（board-2.bin）の形式 — カーネルソースで確認

`drivers/net/wireless/ath/ath11k/core.c`:

```c
magic_len = strlen(ATH11K_BOARD_MAGIC) + 1;      /* "QCA-ATH11K-BRD" + NUL */
magic_len = ALIGN(magic_len, 4);                 /* → 16バイト */
/* 以降は struct ath11k_fw_ie { __le32 id; __le32 len; u8 data[]; } の連鎖 */
```

`hw.h` の ID:

```c
enum ath11k_bd_ie_type        { ATH11K_BD_IE_BOARD = 0, ATH11K_BD_IE_REGDB = 1 };
enum ath11k_bd_ie_board_type  { ATH11K_BD_IE_BOARD_NAME = 0, ATH11K_BD_IE_BOARD_DATA = 1 };
```

つまり:

```
"QCA-ATH11K-BRD\0" + パディング(16B)
  u32 0 (BOARD), u32 len
    u32 0 (BOARD_NAME), u32 len, "bus=ahb..." + pad
    u32 1 (BOARD_DATA), u32 len, <128KB BDF> + pad
```

探索順（`ath11k_core_fetch_bdf`）:

1. `bus=ahb,qmi-chip-id=N,qmi-board-id=M`（+ variant）
2. **`bus=ahb`**（フォールバック）
3. `bus=ahb,qmi-chip-id=N`

→ **board_id が不明でも `bus=ahb` エントリがあれば必ずロードされる**。

## 5. 生成物

`tools/mkboard.py` が SPI ダンプと純正 BDF から作る:

| 出力 | 内容 |
|---|---|
| `wifi/board-oppo_ckb01.ipq8074` | 2,098,160B。純正 BDF 16種（`bus=ahb,qmi-chip-id=0,qmi-board-id=<N>`）+ `bus=ahb` フォールバック |
| `wifi/caldata.bin` | ART+0x1000 の 128KB（参照用。同梱はしない） |

パーサ再実装で 16/16 エントリが読めることを確認済み。

## 6. 適用内容（`tools/apply_wifi.py`）

1. `target/linux/qualcommax/dts/ipq8072-ckb01.dts`
   - 固定11パーティション（`0:ART` を含む）
   - `&wifi { status = "okay"; };`
2. `package/firmware/ckb01-wifi/`（新規）
   - `Makefile`: `lib/firmware/ath11k/IPQ8074/hw2.0/board-2.bin` を install
   - `files/board-2.bin`: `tools/mkboard.py` の生成物（2,098,160B）
3. `.../ipq807x/base-files/etc/hotplug.d/firmware/11-ath11k-caldata`
   - `oppo,ckb01) caldata_extract "0:ART" 0x1000 0x20000 ;;`
4. `target/linux/qualcommax/image/ipq807x.mk`
   - `DEVICE_PACKAGES += ath11k-firmware-ipq8074 kmod-ath11k-ahb ckb01-wifi`

`kmod-ath11k-ahb` は `package/kernel/mac80211/ath.mk` に定義があり、
`DEPENDS+= @TARGET_qualcommax +kmod-ath11k +kmod-qrtr-smd`。

## 7. 検証手順（実機）

1. 起動後 `cat /proc/mtd` に `0:ART` があること
2. `dmesg | grep -i ath11k`:
   - `qmi chip_id ... board_id ...`（実測値を記録）
   - `qmi failed to load bdf` が**出ない**こと
   - `caldata type:` の値
3. `iw phy` に 2.4/5GHz の phy が出ること
4. `/sys/class/ieee80211/` と `dmesg` の MAC が純正と一致すること

## 8. 残る不確定

1. 実際の `qmi-chip-id` / `qmi-board-id`（起動後に dmesg で確定 → 不要エントリを削れる）
2. `0:OEM` / `0:CRASH` の RW 可否（まず read-only で安全側）
3. `eeprom_caldata` の真偽（偽なら hotplug の caldata が効く。真なら不要）
4. 5GHz 側の `wifi1.caldata`（ART+0x33000, 12KB）は mainline では使わない想定
