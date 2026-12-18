# EvvStreamTx-RPI5: Raspberry Pi 5 実機配線

この `hardware/` は EvvStreamTx-RPI5 の実機とシミュレータで共有する論理 I/F 定義です。
GPIO/SPIの実行設定はこのCSVが正本です。`product.json`の対応表から
起動時の`GAR_*`環境へ渡すため、起動scriptへ番号を再記述しません。
基板の資源表は`repos/board`で共有します。
[構成説明](../docs/COMPOSITION.md)に生成物と役割をまとめています。

## 要件・Target capability・binding

`requirements.json` は TX が必要とする装置と電気的条件だけを宣言します。
`binding.json` はその要件を Raspberry Pi 5 Target の resource に結びます。
実際に使えるGPIO/SPI/USB/network、driver、電圧、pinmuxはTarget capabilityの責務です。
そのため `gar hw validate --json --workspace Local/GarStreamTx` で、deploy前にpin conflict、
driver/voltage不足、SPI bus/CS重複、最低SPI速度を確認できます。SSH alias、IP、実機固有の
任意設定はbindingにもartifactにも保存しません。

## 接続するモジュール

| モジュール | 接続先 | アプリから見える I/F |
|---|---|---|
| USB UVC カメラ（OV3660） | Raspberry Pi の USB ポート | `/dev/video0` (`v4l2src`) |
| KY-040 | GPIO17 / GPIO27 / GPIO22 | `periphery.GPIO` |
| ILI9341 | SPI0 CE0 + GPIO23/DC + GPIO24/RST | `/dev/spidev0.0` + GPIO |

ピンごとの接続は [connections.csv](connections.csv) が正本です。GPIO の物理ピン番号は
40-pin header のピン番号、GPIO番号は BCM 番号です。

## 配線上の注意

- KY-040 と ILI9341 は **3.3V** で接続します。GPIO に 5V を入れません。
- KY-040 の `CLK`、`DT`、`SW` が不安定な場合は、それぞれを 10kΩ で 3.3V へプルアップします。
- ILI9341 の `MISO` / `SDO` はこのアプリでは不要です。接続しなくて構いません。
- ILI9341 の `LED` はモジュールの仕様に従います。この構成では 3.3V を想定しています。
- USB カメラはハブを介さず Pi に直結して、最初の確認では唯一の UVC カメラにします。

## Raspberry Pi の事前設定

SPI0 を一度だけ有効化し、再起動します。

```bash
sudo raspi-config nonint do_spi 0
sudo reboot
```

再起動後、次を確認します。

```bash
ls -l /dev/spidev0.0 /dev/video0
v4l2-ctl --device=/dev/video0 --list-formats-ext
```

`/dev/spidev0.0` が無い場合は SPI 設定、`/dev/video0` が無い場合は USB ケーブルまたは
カメラの UVC 認識を確認します。

## アプリ設定との対応

TXはUDP 5601でSource広告を行い、RXの送信要求元へ映像を返すため、RXのIPアドレスを
設定しません。以下はdefaultから変更したい場合だけ
`/etc/gar/gar-stream-tx.env`へ保存する任意設定です。この永続設定は
`gar target deploy`では上書きされません。

```bash
EVV_GPIO_CHIP=/dev/gpiochip0
GAR_CAMERA_DEVICE=/dev/video0
EVV_ENC_CLK_GPIO=17
EVV_ENC_DT_GPIO=27
EVV_ENC_SW_GPIO=22
EVV_STREAM_SOURCE_NAME=EvvStreamTx-RPI5
EVV_STREAM_DISCOVERY_PORT=5601
EVV_LOCAL_DISPLAY=1
EVV_LCD_DC_GPIO=23
EVV_LCD_RST_GPIO=24
```

カメラの実際の native mode に合わせて、必要なら `GAR_CAMERA_WIDTH`、
`GAR_CAMERA_HEIGHT`、`GAR_CAMERA_FPS`、`EVV_CAMERA_CAPS`、`EVV_CAMERA_IO_MODE` も設定します。
このRaspberry Pi 5実機で認識したUVCカメラはMJPEG 2048x1536@30fpsを広告するため、
実機entry pointのcapture既定値は30fpsです。配信Profileは`videorate`後の15fps固定であり、
カメラcapture値とは独立しています。
Raspberry Pi 5ではBCM番号を旧sysfsのglobal GPIO番号として扱わず、
`EVV_GPIO_CHIP=/dev/gpiochip0`と各line番号の組でcharacter device APIを使用します。

実機は`raspberry-pi-5` Target recipeで準備し、共通
`gar-app@gar-stream-tx.service`から非rootの`gar`accountとして起動します。
real `/dev/video0`、`/dev/spidev0.0`、`/dev/gpiochip*`を利用し、gpio-sim/CUSE/Web
Panelは実機へ導入しません。

## KY-040の初期化パラメーター

物理ターゲットの起動処理は`EVV_ENC_DEBOUNCE_US=1000`（要求値1ミリ秒）を初期値とします。
環境変数で機種ごとに変更でき、0で無効にできます。シミュレータは明示的に0を指定します。
値はCLK・DT・SWのGPIO入力に渡し、アプリのクリック数や番号判定の規則は変更しません。
この初期値の実機確認済み対象は別ProductのLyra Zero Wです。このProductの物理ボードでは
未確認のため、高速回転を含めて追従性を確認してから導入してください。
Pythonアプリのartifactにはgar-toolsの共有`gar_gpio_debounce.py`を同梱します。


## 設定の生成

`gpio.csv`は物理入力のデバウンスを1000µs、`spi.csv`はアプリの既存動作に合わせて24MHzを指定します。
シミュレータ固有のデバウンス0だけを`simulation-overrides.csv`へ記載します。
`python tools/product.py hardware --environment simulation`の生成先は`.gar/hardware/simulation/`です。
`requirements.json`・`binding.json`は既存GARの検査契約として残し、CSVとの一致を試験します。
