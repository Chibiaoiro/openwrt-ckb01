# 分解写真とチップ構成

故障した個体を分解し、シールド缶を開けて撮影した記録です。チップの用途は刻印と配置からの推定を含みます。シールド蓋はクリップ式で、こじ開けられます。

## 基板全体

表面（モデム側）。右側がモデム、左側が Wi-Fi、上部中央が LAN ポートです。

![基板表面](images/teardown/board-front.jpg)

裏面（IPQ 側）。中央が IPQ8072A、左側が Wi-Fi 周りです。

![基板裏面](images/teardown/board-back.jpg)

## ルーター側（IPQ）

| チップ | 用途（推定含む） |
|---|---|
| Qualcomm IPQ8072A | ルーター SoC |
| GigaDevice GD25LQ32E | SPI フラッシュ 32Mbit（4MB）、**1.8V 品**（1.65–2.0V）。SOP8-208mil。U-Boot 等を格納 |
| Kingston D2516ECMDXGJD | IPQ 側 DDR3L メモリ 4Gbit（512MB） |
| Qualcomm QCA8075 | 有線 LAN スイッチ／PHY |
| Qualcomm QCN5054 | 5GHz Wi-Fi 無線 |
| Qualcomm QCN5024 | 2.4GHz Wi-Fi 無線 |
| Skyworks SKY85334 系 | 2.4GHz Wi-Fi フロントエンド（アンテナ系統ごとに複数） |
| Skyworks SKY85750 系 | 5GHz Wi-Fi フロントエンド（アンテナ系統ごとに複数） |
| Qualcomm PMP8074 | IPQ 側電源管理（PMIC） |
| GST5009BM LF | LAN 用トランス（LAN ポートごとに1個） |

![IPQ8072AとSPIフラッシュ](images/teardown/ipq8072a-spi-flash.jpg)

![Kingston DDR](images/teardown/kingston-ddr.jpg)

![QCA8075](images/teardown/qca8075.jpg)

![QCN5054](images/teardown/qcn5054.jpg)

![QCN5024](images/teardown/qcn5024.jpg)

![Skyworks 85334-1](images/teardown/skyworks-85334.jpg)

![GST5009BM](images/teardown/gst5009bm.jpg)

## モデム側（SDX55）

| チップ | 用途（推定含む） |
|---|---|
| Qualcomm SDX55（002 A4） | 5G モデム本体（ベースバンド） |
| Jeju Semiconductor JSFCCA5QHAFGA | モデム側 NAND 4Gbit（512MB）＋LPDDR4x 4Gbit（512MB）一体型MCP |
| Qualcomm SDR865 | 5G RF トランシーバ |
| Qualcomm PMX55 | モデム側電源管理 |
| Qualcomm QPM5677 系 | 5G パワーアンプモジュール（n77/n78 帯） |

![SDX55とJeju Semiconductor MCP](images/teardown/sdx55-nand.jpg)

![SDR865](images/teardown/sdr865.jpg)

![PMX55](images/teardown/pmx55.jpg)

![PMP8074](images/teardown/pmp8074.jpg)

![QPM5677](images/teardown/qpm5677.jpg)

![Skyworks 5GHz Wi-Fiフロントエンド](images/teardown/sky85750.jpg)

## アンテナ端子

基板端の金色コネクタ（W3/Y3/BK3/R3、B1/BK2/R1/Y2/BK1/R2/Y1/B2/G1 等）はアンテナ RF テストコネクタで、記号はアンテナ線の色に対応します。UART ではありません。

![アンテナ端子とフロントエンド](images/teardown/antenna-fem.jpg)

## 注意

- SPI フラッシュ GD25LQ32E は 1.8V 品です。3.3V のプログラマやマイコンを直結しないでください（1.8V アダプタ必須）
- 分解・改造は自己責任でお願いします
