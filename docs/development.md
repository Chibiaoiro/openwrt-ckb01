# 開発記録

各課題の調査経緯と結論、開発の時系列をまとめます。仕組みの説明は [architecture.md](architecture.md) / [persistence.md](persistence.md) を参照してください。

## IPQ 側 NAND（FACTORY / OPPO_DATA）— 本プロジェクトでは使用しない

結論（2026-12-06）：IPQ 側のパラレル NAND は、本プロジェクトでは使用しません。調査した範囲では、純正のソフトウェアチェーンでも使われていないと考えています。

調査の経緯：

- DT オーバーレイ＋計装カーネルで段階的に切り分けた結果、QPIC コントローラ自体は健全（クロック・DMA・BAM・レジスタ読み出しすべて正常）なのに、フラッシュチップがピン構成によらず一切応答しませんでした（ready timeout のまま）
- 純正 U-Boot でもパラレル NAND デバイスは登録されていませんでした（`nand device 0` は "No such device"。表示される "Device 1" は QPIC シリアル経由の 4MB SPI NOR の別名でした）
- 純正 IPQ カーネルのデバイスツリーでも NAND コントローラは disabled で、起動ログにも使用形跡はありませんでした
- 以上から、IPQ 側 NAND は AP-HK09 リファレンス設計の名残で、調査した純正 U-Boot・カーネルでは使用を確認できなかった、というのが現時点の結論です
- なお OPPO が実際に使っている NAND はモデム（SDX55）側の 512MB チップで、モデム自身の OS・ファーム・factory が入っています。設定保存の実需はモデム側 `/data` で解決済みのため、この件は終了とします

## 内蔵 eSIM — APDU は通るが、ISD-R だけファームのフィルタで塞がれている（2026-12-12 追記・検証継続中）

- 内蔵 eSIM の旧 SoftBank Air プロファイルは解約済みで、ネットワーク登録が拒否されることを確認しました（掴んでいるのは KDDI 440/50 で forbidden。受信自体は全キャリア良好です）
- 内蔵 eUICC への他社 eSIM 投入は、現在確認した経路では操作できませんでした（SGP.22 の LPA から ISD-R への論理チャネルが QMI では Access denied、MBIM では SelectFailed）。最後に残っていた AT 経由も 2026-12-06 に試行済みで、この CPE 向けファームでは UICC 汎用アクセス自体が無効でした（AT+CSIM は not supported、AT+CCHO は USIM AID でも ERROR、AT+CLAC の一覧に +CCHO/+CGLA は無し）。そもそも SGP.02（M2M 型）のプロファイル管理には SM-SR 側の管理鍵が必須で、ローカルから APDU が通っても管理はできません
- 2026-12-12 の再調査（QRTR 上の QMI UIM を直接叩く）で、従来の「APDU 自体が使えない」という理解は覆りました：**同一 QRTR ソケットを保持したまま** Open Logical Channel → Send APDU → Close Logical Channel を行えば、USIM アプリケーションへの APDU が実際に通ります（呼び出しごとにソケットを閉じるとチャネル所有権が失われ `NOT_SUPPORTED (0x30)` になります）。CLA に論理チャネル番号を入れ、SELECT は `P2=0x0C` が必要です（`P2=0x00` は `6A86`）。実証として EF_ICCID を読めました（生データ `981802501227009407f5` = ICCID `8981200521720049705F`）
- ただし eSIM 管理に必要な操作はすべて QMI レベルで `ACCESS_DENIED (0x52)` となり、カード側の応答に到達しません：基本チャネル APDU、DF 名での SELECT（P1=04、**存在しない AID でも同じ**）、MANAGE CHANNEL（INS=0x70、**AID なしでも同じ**）、ISD-R AID の Open Logical Channel。CLA を `0x41/0x81/0xC1` に変えても同じで、引用符ではなく **APDU の内容で拒否するフィルタ**です。モデム内蔵の正規 QMUX テストツール `qmi_simple_ril_test`（`logical_channel` / `send_apdu`）も同じ制限（`0x30` / `0x52`）に当たり、転送方式の問題ではありませんでした
- カードの素性：物理スロット2（QMI slot=1）のみ存在し、`is_euicc=0`・EID なし・アプリケーションは USIM AID（`…0000` / `…0001`）のみで ISD-R はカード状態に出ません。ATR は ST33 系 eUICC 形式に似ていますが、モデムは eUICC として扱っていません。`GET DATA`（EUICCInfo）は `6D00`、パス選択（P1=08/09）は `6A82` でした
- その他の経路：MCM の `uim_test_client` は APDU/論理チャネルに非対応で IPC init も失敗、DIAG に UIM 用 API は無く、`libmodem_chip.so` の `QmiSim::GetProfile` / `SwitchProfile` は `/usr/bin/modem_mng` 内部用（公開 CLI・ソケット無し）で、プロファイルのダウンロードではなく AID/スロット切替の域です。`/etc/sec_config` の UIM 行（gid 1001）で許可されるクライアントでも結果は同じでした
- セッション系メッセージも再検証済み（2026-12-12）：session_type=6（GW provisioning）では Read Transparent / Read Record / Get File Attributes が成功します（type 1〜3 は `INTERNAL (0x03)`、0/4/5/8/9 は `NOT_SUPPORTED (0x30)`）。EF_DIR は2レコードのみで、AID `…0000`（ラベル "Wireless City Planning"）と `…0001`（ラベル "SoftBank"）の USIM アプリだけでした。ISD-R のレコードは無く、セッションへの AID 指定も無視されます
- Change Provisioning Session は session_type=10 のみ成功します（activate / deactivate とも `result=0`）。activate 中はカードステータスの GW プライマリ表示が消えますがアプリ自体は無傷で、deactivate 直後は app0 が detected に落ちますが、数分でファームが自動的にベースラインへ復旧しました（実測）。type=10 で ISD-R を activate すると `INTERNAL (0x03)` です。`libmodem_chip.so` の逆アセンブルで裏付けも取れています：`QmiSim::SwitchProfile` はメッセージ `0x38`（Change Provisioning Session）を activate のみ送信し、`GetProfile` は session_type=6 で EF_DIR を Read Record する実装でした。つまりベンダの "プロファイル切替" は上記2つの USIM アプリの切替であって、プロファイルのダウンロードではありません
- フィルタの形状も確定しました：Open Logical Channel は AID が `A0000005591010` で始まると（末尾不問）`0x52`、1バイトでも違うとカードに届いて `6A82` が返ります。実行 uid/gid（root / radio / system / mcm）を変えても結果は同一でした。AT はモデム内部の smd7 からも `+CSIM` operation not supported / `+CCHO` ERROR で再確認済みです。MBIM（`mbimd` の MSUICC サービス）も裏側は同じ QMI UIM なので同フィルタに当たります（従来の `SelectFailed` と整合）。ルータ側・モデム側とも eSIM 管理用 UI / バイナリは存在しませんでした（`modem_mng` の RPC は公開 CLI・ソケット無し）
- 結論（2026-12-12 時点）：カード上に ISD-R が露出せず、ファームも ISD-R AID を接頭辞で拒否するため、**ローカルから eSIM プロファイルを投入・切替はできません**。残る理論上の経路は DIAG の GSDI サブシステムですが、コマンド形式の公開情報が得られず、到達してもファクトリ権限が必要な見込みです。物理 SIM の差し替えか物理 eSIM アダプタ（5ber 等）を使うのが現実解です
- 全経路の棚卸し（2026-12-12 追加）：SAP（svc 25）は APPS 側 `libqmi_sap.so` の IDL が登録用2メッセージのみで APDU 転送メッセージ自体が存在せず、QRTR 直叩きは Cid 登録なしで `0x39` でした。MBIM は専用クライアントで実測し、OPEN_CHANNEL（USIM1/2）・APDU SELECT MF は成功、GET DATA は `6d00`、APDU での SELECT ISD-R は FAILURE、OPEN_CHANNEL ISD-R は SELECT_FAILED（`0x87430002`）で、裏側の QMI フィルタと一致しました。APP_LIST の列挙も USIM 2アプリのみでした。QMI AT サービス（svc 8）は正しい集約 TLV で ack 成功まで到達しますが応答 indication が返らず、そもそも `+CSIM` は smd7 で not supported が確定しています。CAT（svc 10）は空セッションの応答のみです。MCM は `mcm-core` 起動後も QRTR サービス探索で client init に失敗し（strace で確認）、仮に動いても APDU コマンドはありません。ファーム全セグメントをスキャンしたところ、ISD-R AID のバイト列と mmgsdi 関連文字列は `modem.b20`（AID は `modem.b23` にも1件）にありましたが、署名済みファーム内のためパッチはできません。DIAG は diagchar が `diaglog_listener` に排他使用されていて書込みがブロック/EIO となり、QRTR DIAG CMD ポートへの生パケット送信はモデム再起動（凍結）を誘発したため中止しました
- eUICC メッセージ群の実測（2026-12-12 追加）：ファームウェアの QMI UIM には libqmi 未定義のメッセージ（Get ATR `0x41`、Get SIM Profile `0x52`、Get Profile Info `0x64`、Get EID `0x65`、Add Profile `0x68`、Terminal Capability `0x6A`、Default Server Address `0x6D`、Read BER TLV `0x6F`、Map Provisioning Sessions `0x6E`、SAP Connection/Request `0x3C`/`0x3D` 等）が存在しますが、実測では Get ATR と Terminal Capability（GET）以外は NOT_SUPPORTED / INTERNAL でした。SAP は CHECK_STATUS のみ成功し、CONNECT は slot1 で ACCESS_DENIED、slot2 で NOT_SUPPORTED とポリシーで拒否されます。APDU で両プロファイルの EF_IMSI / EF_SPN を読み取り、USIM1（"Wireless City Planning"）= IMSI `441000011521107`、USIM2（"SoftBank"）= IMSI `44020943100962`（440/20）であることを確認しました。カード自体に ISD-R は存在せず（EF_DIR は USIM 2アプリのみ）、`is_euicc=0` です
- 非 SoftBank 接続の可否（2026-12-12 追加）：USIM1（MCC441）プロファイルで KDDI 440/50 への登録を試みましたが、手動選択でも自動でも登録拒否（CEREG stat=3 rejected / NAS reg_state=3 denied）となり、これはモデム側設定ではなく契約側（IMSI が開通していない）要因です。プロビジョニング切替（prov type10）では RIL の加入者情報（AT+CIMI）は切り替わらず、Set SIM Profile も INTERNAL でした。したがって現行カードのプロファイルでは、eSIM 投入も非 SoftBank 回線への接続も実現できません。有効な非 SoftBank 契約の物理 SIM / 物理 eSIM アダプタ（5ber 等）があれば、空きスロットに挿す形が現実解です
- 追加検証（2026-12-12）：PLMN スキャンでは 44100（available表示）/ SoftBank 44020 / KDDI 44050・44051 / DOCOMO 44010 等が可視でしたが、44020（SoftBank）と 44010（DOCOMO）への手動選択登録も拒否（CEREG stat=3）され、IMSI `441000011521107` はいずれのホスト網にも開通していないことが確定しました。AT+CRSM では EF_IMSI の読み取りのみ可能で EF_FPLMN 等は存在せず、MCM_ATCOP_CLI は diag 初期化に失敗します。¥1,000 以下での現実解は「初期費用0円キャンペーン中のMVNO物理SIM」か「AliExpress最安9eSIM（約¥1,000前後）＋無料発行MVNO eSIM」のみで、いずれも別途有効な契約が必要です

## LAN の不具合 — 真因と修正

- 症状：テストビルドでは起動後に br-lan に IPv4 が付かず、dropbear が起動せず、ファイアウォールの LAN ゾーンにも入らないため、SSH 観測にはコンソールからの手動設定が毎回必要でした
- 真因：初回起動時の自動生成に任せたデフォルト設定で、LAN が DHCP クライアントとして生成されるなど、実機の構成と合っていなかったこと
- 修正：Release 1.0.0 では検証済みの静的設定（`/etc/config/network`＝br-lan（lan1+lan2）・192.168.1.1/24、`firewall`、`dhcp`）をイメージに同梱し、初回起動からファイアウォール有効のまま SSH / LuCI が使えるようにしました

## 壁コンセント常設（WAN 側）で見つかった問題

分譲マンションの LAN 配線方式（壁コンセントから ISP のグローバル IP が DHCP で直接配られる）で本機を常設ルーターにした際に実機で判明した点（2026-12-06）：

- **スタンドアロン（非ブリッジ）の DSA ポートでは受信が CPU に届かない**：lan2 を単独の WAN デバイスにすると、リンクアップしカウンタは動くのに DHCP 応答を含めフレームが一切届きませんでした。lan2 をブリッジ（br-wan）化し、PC 有線の MAC をクローンすることで即座に解決しました。壁設置ではこの br-wan 構成が正です
- 復元したネットワーク設定が起動時に適用されない問題と DHCP の起動レースについては [persistence.md](persistence.md) の「復元後のサービス再起動」を参照（1.0.3 で修正済み）
- この構成で公開 IP の取得、インターネット疎通、WireGuard リスナー（UDP 51820）の常設まで確認済みです

## 突然の電源断 — 切り分け結果

常用開始後、本機が数分〜十数分間隔で突然落ちる事象が発生しました（2026-12-06）。モデムと IPQ の uptime が揃ってリセットされます。切り分けの結果、原因は電源供給路と確定しました：

- モデム側 PMIC の電源オン理由レジスタ（debugfs の regmap `spmi0-08`、アドレス 0x8C0 から 0x10 バイト）を落下後に読むと、複数回とも同一の署名でした：0x8C0 = 0x42（**SMPL＝瞬時電源喪失**＋warm reset）、0x8C5 = 0x00（ウォッチドッグ・ソフト要因なし）、0x8C7 = 0x08（**DVDD レールのブラウンアウト発生**）
- 温度（モデム 37〜40℃／IPQ 46〜48℃）、モデム側 NAND のエラー、watchcat 等のソフトウェア要因は否定済み。負荷は「余裕のない電源への最後の一押し」にはなり得ますが、直接原因ではありません
- 残る切り分けは物理のみです：DC プラグの挿し直し・接触確認、電源タップを介さない別コンセント、AC アダプタ交換（純正 OPPO OPC3HAJH、12V/3A・センタープラス）
- 落下しても 1.0.3 以降は WAN・DHCP・Wi-Fi が無介入で復旧するため、常用自体は継続できています

## 時系列

- 2026-11-28：musashino 氏の `devadd/ckb01` ブランチを起点に移植開始。UART コンソールの特定（底面 micro-USB 形状ポート）
- 2026-12-02：RAM ブートに初成功。以後、起動後約1〜4分での強制リブートが課題になる
- 2026-12-04〜05：baiyunquan 氏の Issue #1 により PCIe MSI 問題が判明。GICv2m 化で `heartbeat ok` が継続し、8 時間超の連続稼働を確認
- 2026-12-05：純正の更新機構（モデム `/data` 経由）でスティック無し自律起動と設定の永続化を達成
- 2026-12-05〜06：NAND 調査（上記結論で終了）、eSIM 調査（上記結論）
- 2026-12-06：リリース 1.0.0（out32）をビルドし、モデム `/data` 経由でデプロイ。LAN 修正・アプリ永続化（`/opt/apps`）・`.bak` 自動復旧・heartbeat の syslog 化を含む。スティック無し起動、起動直後からの 192.168.1.1（ファイアウォール有効のまま SSH ログイン成功）、設定の自動復元、ckb01-save 後の電源ブチ切りテスト（再起動→SSH 再ログイン）まで実機で確認し、常用環境として稼働中
- 2026-12-06（続き）：壁コンセント常設を実施（br-wan 方式で公開 IP 取得）。DHCP 起動レースの修正（1.0.2→1.0.3 で stop-wait-start 化＋復元後のネットワーク再起動）、Wi-Fi の常用設定（SSID「CKB01」、5GHz HE80＋2.4GHz HE20）、PC の DHCP 化まで完了
- 2026-12-06（続き）：突然の電源断を PMIC レジスタで電源供給路の問題と確定（上記）。Tailscale をモデム側ストレージ方式で導入（[persistence.md](persistence.md) 参照）。リリースは 1.0.3 まで公開
- 2026-12-06：リリース 1.0.4（autosave の時計ゲート）で、本リポジトリの開発は一旦完了とします。今後の大きな進展（土台の更新、NSS の成熟、5G データ通信）は上流・界隈の成果待ちです
- 2026-12-07：リリース 1.0.5（軽量化、kmod-tun + OpenVPN と strongSwan の同梱、uhttpd の HTTPS 8443 既定焼き込み）、1.0.6（zram swap の追加、strongSwan IKEv2 一式の追加）
- 2026-12-10〜11：1.0.7 で Wi-Fi 予約メモリを 512MB 機向けに修正（MemTotal 約 41.9MB 増加を確認）、設定保存の世代安全化（検証を通ったものだけ世代回転）、strongSwan / kmod-ipsec の削除、cp210x ドライバの焼き込み、zram 既定値の焼き込み
- 2026-12-12：1.0.8 で OS 本体の squashfs 圧縮化（ハイブリッド構成、MemAvailable 約 38MB 増加）。詳細は CHANGELOG.md と [squashfs-hybrid.md](squashfs-hybrid.md)
