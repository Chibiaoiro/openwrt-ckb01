# アーキテクチャ

CKB01 のブートの全体像と、IPQ8072A（AP 側）と SDX55（モデム側）の役割分担、安定動作に必要だった修正の背景をまとめます。

## ブートの全体像

CKB01 の IPQ 側 OS イメージは、IPQ 自身のフラッシュではなく **モデム（SDX55）側** に置かれています。

### 通常起動時

1. 電源投入
2. モデム（SDX55）が起動し、内蔵ストレージ（Jeju Semiconductor 製 MCP の NAND）上のマスターイメージ（`/usr/lib/oppo/ipqimage.bin`）から提示用 FAT ボリュームを用意して、USB ガジェットとして IPQ に提示する
3. IPQ の U-Boot（`bootipq_usb`）がその FAT ボリュームから `uImage-initramfs.itb` を読み込む
4. IPQ 上で OpenWrt が起動する
5. 起動後、設定アーカイブがモデム側 `/data` から自動復元される（[persistence.md](persistence.md)）

### 更新時（通常起動時とは別の処理です）

1. モデム側の永続領域 `/data`（UBIFS）に新しい `uImage-initramfs.itb` を置く
2. 完全な電源断→再投入を行う
3. モデムの純正スクリプト `/usr/lib/oppo/init_ipq_image2.sh` が、`/data` のイメージで提示用 FAT ボリューム（マスター）を再構築・検証し、`/data` 側のコピーを消す
4. 以後の通常起動は新しいマスターから行われる

つまり「更新時に /data のファイルでマスターを作り直す」「通常起動時は作り直し済みのマスターから起動する」の2段階です。純正 itb を同じ経路で置けば純正への復元も同じ手順になります（[recovery.md](recovery.md)）。

## IPQ とモデムの役割分担

| 担当 | 内容 |
|---|---|
| IPQ8072A | OpenWrt 本体、Wi-Fi（QCN5024/5054）、有線 LAN、ルーティング |
| SDX55（モデム） | 起動イメージの保持と提示、設定アーカイブの置き場（`/data`）、IPQ の監視（ハートビート） |

- モデム側は完全な純正状態のままです（ウォッチドッグや service_daemon の改変なし）
- モデムは IPQ からのハートビート応答を監視しており、応答が途絶えるとモデム側の判断で再起動がかかります。この監視を純正のまま通過できることが安定動作の条件でした

## 強制リブートの根本原因（MSI）と修正

当初、すべてのビルドが電源投入から約1〜4分でモデム側監視により強制リブートされていました。

- 原因は **PCIe の MSI 配送**でした。モデム（SDX55）が DMA で書く完了イベントの一部が、PCIe コントローラ内蔵の MSI コントローラ（DWC）に捕捉されず、MHI チャンネルが全て RUNNING でもモデム側サービスが一切応答しない状態になっていました
- 修正は DTS で PCIe0 の `msi-parent` を DWC 内蔵から SoC の **GICv2m** に切り替えることです（`patches/0997-ckb01-dts-msi-gicv2m.patch`）
- この原因特定と A/B 検証は [baiyunquan](https://github.com/baiyunquan/SoftBank-Air-5-OpenWrt) 氏によるもので、[Issue #1](https://github.com/Chibiaoiro/openwrt-ckb01/issues/1) で共有していただきました。修正後は `heartbeat ok` が 9 秒間隔で流れ続け、8 時間超の連続稼働を確認しています

## MHI 関連の修正

- `patches/0995-mhi.patch`：MHI のチャンネル構成を純正準拠の qcom v1 セットへ切り替え
- `patches/0996-...patch`：MHI の runtime PM 無効化
- ハートビート用デーモンの修正版（応答側の peer 設定・タイムアウト付き接続）。出力はコンソールではなく syslog に送るようにし、シリアルコンソールは静かになりました

## 関連ドキュメント

- 永続化の仕組み：[persistence.md](persistence.md)
- 開発経緯（時系列）：[development.md](development.md)
