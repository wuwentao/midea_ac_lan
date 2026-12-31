# Midea AC LAN

[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg)](https://github.com/hacs/integration)
[![Stable](https://img.shields.io/github/v/release/wuwentao/midea_ac_lan)](https://github.com/wuwentao/midea_ac_lan/releases/latest)
[![codecov](https://codecov.io/gh/wuwentao/midea_ac_lan/branch/main/graph/badge.svg)](https://app.codecov.io/gh/wuwentao/midea_ac_lan/tree/main)
[![Downloads](https://img.shields.io/github/downloads/wuwentao/midea_ac_lan/total)](https://github.com/wuwentao/midea_ac_lan/releases)
[![Stars](https://img.shields.io/github/stars/wuwentao/midea_ac_lan)](https://github.com/wuwentao/midea_ac_lan/stargazers)

[English](README.md) | [简体中文](README_hans.md) | 繁體中文 | [Discord 交流群](https://discord.com/invite/ZWdd2fXndn) | [QQ 群](https://qm.qq.com/q/l53SGEwlZ6)

## 導覽

- [1. 重要通知](#important-notice)
- [2. 專案架構](#2-專案架構)
- [3. 支援的品牌](#3-支援的品牌)
- [4. 支援的家電與文件索引](#4-支援的家電與文件索引)
- [5. 支援的 App 與雲端](#5-支援的-app-與雲端)
- [6. 安裝 midea_ac_lan](#6-安裝-midea_ac_lan)
  - [6.1 透過 HACS 安裝](#61-透過-hacs-安裝)
  - [6.2 使用腳本安裝](#62-使用腳本安裝)
  - [6.3 手動安裝](#63-手動安裝)
- [7. 新增裝置](#7-新增裝置)
  - [7.1 自動探索](#71-自動探索)
  - [7.2 手動設定](#72-手動設定)
  - [7.3 僅列出所有家電](#73-僅列出所有家電)
- [8. 設定](#8-設定)
  - [8.1 IP 位址](#81-ip-位址)
  - [8.2 更新間隔](#82-更新間隔)
  - [8.3 額外的感測器與開關實體](#83-額外的感測器與開關實體)
  - [8.4 自訂](#84-自訂)
  - [8.5 僅雲端裝置的雲端控制](#85-僅雲端裝置的雲端控制)
- [9. 偵錯與測試](#9-偵錯與測試)
- [10. 貢獻指南](#10-貢獻指南)
  - [10.1 新增裝置](#101-新增裝置)
- [11. 贊助本專案](#11-贊助本專案)
- [12. 統計](#12-統計)

透過區域網路或 Midea Cloud 控制你的美的 M-Smart 家電。

- 在 Home Assistant 介面中探索並設定家電。
- 建立額外的感測器與開關，方便控制家電。
- 透過持續的 TCP 連線即時同步區域網路裝置的狀態。
- 對於僅支援雲端控制的裝置，可透過 Midea Cloud 查詢狀態及控制裝置，方式與 SmartHome、美的美居等 App 一致。

> **Wi-Fi 模組的連線機制**｜對於支援區域網路控制的裝置，`midea_ac_lan` 會在區域網路內傳送控制指令並查詢裝置狀態。即使只使用區域網路控制，裝置內建的 Wi-Fi 模組連上網路後仍會嘗試連線至 Midea Cloud。若禁止裝置存取網際網路，Wi-Fi 模組可能每隔約 3 分鐘自動重新啟動一次，再次檢查能否連上 Midea Cloud，直到連線成功。這是 Wi-Fi 模組本身的硬體與韌體設計，與本整合是否啟用雲端控制無關。

> ✨ **v2026.12.0 新功能｜雲端控制（實驗性）**
>
> `midea_ac_lan` **優先使用區域網路（LAN）控制**。部分新款 TLS 裝置（`udp_version >= 4`）的韌體僅支援雲端控制。依一般流程探索並新增裝置後，可在裝置設定中啟用**雲端控制**（預設關閉）。啟用後，這些裝置的所有狀態查詢與控制指令都會經過 Midea Cloud。**若裝置韌體不支援區域網路控制，本整合也無法啟用此功能。**

⭐如果這個元件對你有幫助，請幫忙按個星星，這對我是很大的鼓勵。

**_❗注意：本整合需要 Home Assistant 2024.4.1 或更新版本_**

<a id="important-notice"></a>

## 1. ❗❗❗❗❗❗重要通知❗❗❗❗❗❗

> 注意：雲端登入用於取得家電的 Token 與 Key。請選擇擁有該家電的同一個 [App／雲端](#5-支援的-app-與雲端)。可用性會依帳號、地區與裝置而異；NetHome Plus 目前無法取得 Token，但仍保留此選項。
> ❗ SmartHome：請勿從其他 App 遷移帳號。你必須註冊新帳號並重新加入家電；遷移過來的帳號無法取得家電 Token。

1. 目前的 美的美居 與 SmartHome Token API 服務，需要以個人 App 帳號登入，且家電必須已綁定在該帳號下，才能取得 Token。美的日後可能會逐步關閉這些 Token API 服務，屆時可能無法再加入新家電。
2. 對於已成功加入的家電，請務必**將家電的 `.json` 設定檔複製或備份到 HAOS 以外的裝置**，以備日後使用。舊的 v2 協定家電沒有 `.json` 設定檔，因此只有 v3 協定的家電需要備份。
3. 若要取得或還原裝置的 `.json` 設定檔，請參閱[偵錯與測試](doc/debug.md#4-obtain-device-json-configuration)。要還原備份時，請在加入家電之前，把 `<device_id>.json` 複製回 `/config/.storage/midea_ac_lan/`。選擇該家電時，整合會自動載入已儲存的設定，因此不需要手動輸入 Token 與 Key。
4. 原因：美的 v1 區域網路 API 在最初設計時，假設用戶端的通訊本來就已加密，因此雲端服務所產生、並在這段加密通訊中使用的 Token，並未設定到期時間。然而，GitHub 上許多 Home Assistant 外掛使用的是被破解的用戶端加密方式。由於這些 Token 無法過期，因此形成安全風險。美的可能因此逐步關閉上述雲端 Token API 服務，並轉往新的 v2 雲端控制 API，最終讓 v1 區域網路控制 API 無法使用。

> 如果偵錯記錄中出現預設帳號登入或 Token 錯誤，可以忽略。預設帳號沒有綁定任何家電，而目前的 Midea Cloud 服務只會透過含有有效美的家電的個人帳號核發裝置 Token。若要排查登入或 Token 取得失敗的問題，請改用你自己的帳號重試，並查看對應的偵錯記錄。

## 2. 專案架構

Midea AC LAN 分成三個儲存庫，各自負責不同的工作：

| 專案                                                       | 職責                                                                                   | 安裝方式                                                                                |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| [`midea_ac_lan`](https://github.com/wuwentao/midea_ac_lan) | 本 Home Assistant 整合：設定流程、實體、服務與使用者介面。                             | 透過 HACS 或手動安裝本整合。                                                            |
| [`midea-lan`](https://github.com/wuwentao/midea-lan)       | 整合所使用的 Python 函式庫，負責裝置探索、驗證、加密、雲端 Token／Key 取得與家電協定。 | 依 [`manifest.json`](custom_components/midea_ac_lan/manifest.json) 鎖定的版本自動安裝。 |
| [`midea-lua`](https://github.com/wuwentao/midea-lua)       | 家電 Lua 協定檔案的存檔，在研究或新增裝置支援時作為參考。                              | 不是執行時期相依套件；使用者不需要安裝。                                                |

一般使用 Home Assistant 時，只需要安裝 `midea_ac_lan`。它會透過 `midea-lan` 與家電通訊；`midea-lua` 是提供貢獻者使用的協定研究資料。

新增或修正裝置支援時，請先在 `midea-lua` 中找到或貢獻對應的 Lua 協定，接著在 `midea-lan` 實作協定行為，最後在 `midea_ac_lan` 將屬性對外提供為 Home Assistant 實體。因此，一項變更可能需要在這些儲存庫之間提交相互連結的 Pull Request。

## 3. 支援的品牌

![ariston](brands/ariston.png) ![beverly](brands/beverly.png) ![bugu](brands/bugu.png) \
![carrier](brands/carrier.png) ![colmo](brands/colmo.png) ![comfee](brands/comfee.png) \
![electrolux](brands/electrolux.png) ![invertor](brands/invertor.png) ![littleswan](brands/littleswan.png) \
![midea](brands/midea.png) ![netsu](brands/netsu.png) ![ProBreeze](brands/probreeze.png) \
![rotenso](brands/rotenso.png) ![toshiba](brands/toshiba.png) ![vandelo](brands/vandelo.png) \
![wahin](brands/wahin.png)

以及更多。

## 4. 支援的家電與文件索引

> **_❗注意：每一種家電類型，請依照下列文件設定支援的功能與參數。請先在美的 App 中確認家電支援該功能，再啟用它。_**

請參閱下方的文件連結，了解各類型家電支援的功能與使用方式。

| 類型 | 名稱              | 文件               |
| ---- | ----------------- | ------------------ |
| 10   | 電源電器          | [10.md](doc/10.md) |
| 13   | 燈具              | [13.md](doc/13.md) |
| 14   | 電動窗簾          | [14.md](doc/14.md) |
| 17   | 電動曬衣架        | [17.md](doc/17.md) |
| 26   | 浴室暖風機        | [26.md](doc/26.md) |
| 34   | 水槽洗碗機        | [34.md](doc/34.md) |
| 40   | 吊扇燈            | [40.md](doc/40.md) |
| 70   | 調味機            | [70.md](doc/70.md) |
| 9A   | 微蒸烤一體機      | [9A.md](doc/9A.md) |
| 9B   | 微波蒸氣烘烤爐    | [9B.md](doc/9B.md) |
| 9C   | 廚房整合家電      | [9C.md](doc/9C.md) |
| A1   | 除濕機            | [A1.md](doc/A1.md) |
| AC   | 冷氣機            | [AC.md](doc/AC.md) |
| AD   | 空氣盒子          | [AD.md](doc/AD.md) |
| B0   | 微波爐            | [B0.md](doc/B0.md) |
| B1   | 電烤箱            | [B1.md](doc/B1.md) |
| B2   | 蒸箱              | [B2.md](doc/B2.md) |
| B3   | 餐具消毒櫃        | [B3.md](doc/B3.md) |
| B4   | 烤麵包機          | [B4.md](doc/B4.md) |
| B6   | 排油煙機          | [B6.md](doc/B6.md) |
| B7   | 智慧燃氣爐        | [B7.md](doc/B7.md) |
| B8   | 掃地機器人        | [B8.md](doc/B8.md) |
| BF   | 微波蒸氣爐        | [BF.md](doc/BF.md) |
| C1   | 電熱壁掛爐        | [C1.md](doc/C1.md) |
| C2   | 馬桶              | [C2.md](doc/C2.md) |
| C3   | 熱泵 Wi-Fi 控制器 | [C3.md](doc/C3.md) |
| C8   | 酒櫃              | [C8.md](doc/C8.md) |
| CA   | 冰箱              | [CA.md](doc/CA.md) |
| CC   | MDV Wi-Fi 控制器  | [CC.md](doc/CC.md) |
| CD   | 熱泵熱水器        | [CD.md](doc/CD.md) |
| CE   | 新風機            | [CE.md](doc/CE.md) |
| CF   | 熱泵              | [CF.md](doc/CF.md) |
| D9   | 洗烘一體機        | [D9.md](doc/D9.md) |
| DA   | 直立式洗衣機      | [DA.md](doc/DA.md) |
| DB   | 滾筒洗衣機        | [DB.md](doc/DB.md) |
| DC   | 乾衣機            | [DC.md](doc/DC.md) |
| E1   | 洗碗機            | [E1.md](doc/E1.md) |
| E2   | 電熱水器          | [E2.md](doc/E2.md) |
| E3   | 瓦斯熱水器        | [E3.md](doc/E3.md) |
| E6   | 瓦斯壁掛爐        | [E6.md](doc/E6.md) |
| E8   | 電燉鍋            | [E8.md](doc/E8.md) |
| EA   | 電子鍋            | [EA.md](doc/EA.md) |
| EB   | 保溫烹飪器具      | [EB.md](doc/EB.md) |
| EC   | 電壓力鍋          | [EC.md](doc/EC.md) |
| ED   | 飲水機            | [ED.md](doc/ED.md) |
| EF   | 飲品機            | [EF.md](doc/EF.md) |
| FA   | 電風扇            | [FA.md](doc/FA.md) |
| FB   | 電暖器            | [FB.md](doc/FB.md) |
| FC   | 空氣清淨機        | [FC.md](doc/FC.md) |
| FD   | 加濕器            | [FD.md](doc/FD.md) |

## 5. 支援的 App 與雲端

設定清單來自 `midea-lan` 中的 [`SUPPORTED_CLOUDS`](https://github.com/wuwentao/midea-lan/blob/main/midealan/cloud.py)：

| 設定時顯示的選項 | 雲端實作          | 備註                                                                  |
| ---------------- | ----------------- | --------------------------------------------------------------------- |
| 美的美居         | `MeijuCloud`      | 請使用已綁定該家電的個人帳號。                                        |
| SmartHome        | `SmartHomeCloud`  | 請使用新註冊的個人帳號；從其他 App 遷移過來的帳號無法取得家電 Token。 |
| Midea Air        | `MideaAirCloud`   | 使用舊版 Midea Air 雲端後端。                                         |
| NetHome Plus     | `MideaAirCloud`   | 使用舊版後端。目前無法取得 Token，但仍保留此選項。                    |
| Ariston Clima    | `MideaAirCloud`   | 使用舊版後端。                                                        |
| TSmartLife       | `TSmartLifeCloud` | 東芝的海外（日本以外）App；使用與 Toshiba Iolife 分開的雲端部署。     |
| Toshiba Iolife   | `ToshibaIOLife`   | Toshiba Iolife App 與雲端，與 TSmartLife 分開。                       |

請選擇家電註冊所在 App 對應的選項。某個 App 的帳號通常無法存取註冊在其他雲端的家電。清單中列出某個後端，代表本整合已實作其登入流程；能否成功取得 Token／Key，仍取決於雲端服務、帳號所屬地區與家電。

## 6. 安裝 midea_ac_lan

### 6.1 透過 HACS 安裝

> [!IMPORTANT]
>
> 1. Home Assistant <= 2026.10：請先按照 [HACS 安裝指南](https://hacs.xyz/docs/use/download/download/)在 Home Assistant 中安裝 `HACS`。
> 2. Home Assistant >= 2026.11：`HACS` 會以 `Marketplace` 整合的形式內建於 Home Assistant。請前往[`設定 > 裝置與服務 > Marketplace`](https://my.home-assistant.io/redirect/integration?domain=marketplace)。

[![Open your Home Assistant instance and open "midea_ac_lan" inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=wuwentao&repository=midea_ac_lan)

點選上方按鈕在 HACS 開啟本整合後，按「下載」完成安裝，再**重新啟動 Home Assistant**。

### 6.2 使用腳本安裝

> 請在 HA 終端機或 SSH 附加元件中執行此腳本

```shell
wget -O - https://github.com/wuwentao/midea_ac_lan/raw/main/scripts/install.sh | ARCHIVE_TAG=latest bash -
```

### 6.3 手動安裝

1. 從[最新版本](https://github.com/wuwentao/midea_ac_lan/releases/latest)下載 `midea_ac_lan.zip`
2. 解壓縮 `midea_ac_lan.zip`。
3. 將解壓縮後的檔案複製到 Home Assistant 的 `/config/custom_components/midea_ac_lan`，使 `manifest.json` 直接位於 `/config/custom_components/midea_ac_lan/` 之下。
4. **重新啟動 Home Assistant**。

重新啟動後，依序開啟 `[設定]`、`[裝置與服務]`、`[整合]`、`[Midea AC Lan]`，完成初始設定並加入你的家電。

## 7. 新增裝置

**_❗注意：請先在路由器中為家電設定固定 IP 位址，以免設定完成後家電的 IP 位址改變。_**

安裝完成後，請在 Home Assistant 的整合頁面搜尋並加入 `Midea AC LAN` 整合。若要加入多台家電，請重複加入此整合，並每次都執行自動設定。

或點擊 [![Configuration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=midea_ac_lan)

**_❗注意：設定過程中，你可能需要登入[支援的 App／雲端](#5-支援的-app-與雲端)，因為家電的 Token 與 Key 必須從其雲端服務取得。所有家電設定完成後，請備份每一台 v3 協定家電的 `.json` 設定檔以備日後使用。請參閱[取得裝置 JSON 設定](doc/debug.md#4-obtain-device-json-configuration)。_**

> 要還原備份時，請在加入家電之前，把 `<device_id>.json` 複製到 `/config/.storage/midea_ac_lan/`。選擇該家電時，整合會自動載入，不需要手動輸入 Token／Key。

完成美的帳號登入後，點擊「新增裝置」即可加入家電。你可以重複這個流程來加入多台家電。

### 7.1 自動探索

使用此選項時，整合可以探索並列出網路上或指定 IP 位址的美的 M-Smart 家電。從清單中選擇一台即可加入。

你也可以用 IP 位址在指定網段內搜尋，例如 `192.168.1.255`。

**_❗注意：自動探索需要你的家電與 Home Assistant 位於同一個子網路，否則無法探索到家電。你也可以直接輸入 IP 位址。_**

### 7.2 手動設定

如果你先前已透過其他整合手動設定過家電，或已有 Token／Key 備份，可以手動加入家電。

- 家電代碼
- 家電類型（[支援的家電與文件索引](#4-支援的家電與文件索引)其中之一）
- IP 位址
- 連接埠（預設 6444）
- 協定版本
- Token
- Key

> 除非你清楚自己在修改什麼，否則請勿更動家電設定。加入錯誤的家電設定，可能導致家電狀態異常或無法控制。

### 7.3 僅列出所有家電

使用此選項時，你可以列出網路上所有可探索到的美的 M-Smart 裝置，以及它們的 ID、類型、SN 等資訊。

**_❗注意：並非所有支援的裝置都會列在這裡。如果某個裝置無法被掃描到，可能是目前尚未支援。_**

## 8. 設定

設定位於 `設定 -> 裝置與服務 -> Midea AC LAN -> 裝置 -> 設定`。
當家電的 IP 位址改變時，你可以重新設定 IP 位址。
你也可以新增額外的感測器與開關實體，或自訂你的家電。

> ❗❗❗ 家電成功加入後，並非所有功能都預設啟用。你仍需要調整設定，主要是依照家電支援的功能，手動啟用或停用各項功能。

![Configure](doc/imgs/configure.png)

### 8.1 IP 位址

設定家電的 IP 位址。當家電的 IP 位址改變時，可以在此重新設定。

### 8.2 更新間隔

設定主動更新單一家電狀態的間隔，單位為秒。預設為 30，設為 0 則停用主動更新。
大多數美的家電會主動通知狀態變化， \
因此即使將更新間隔設為「0」，HA 的狀態更新仍能正常運作。 \
本元件也會定期主動查詢裝置狀態，預設時間為 30 秒。 \
部分家電在狀態改變時不會主動通知，因此狀態在 HA 中的同步會比較慢。 \
如果你非常在意狀態的同步速度，可以嘗試把狀態更新間隔設得更短。

**_❗注意：更新間隔越短，可能代表耗用的資源越多_**

### 8.3 額外的感測器與開關實體

設定完成後，預設可能只會產生一個或少數幾個主要實體（例如 `climate` 溫控實體）。如果你想把其他屬性提供為額外的感測器或開關實體，請在 Midea AC LAN 整合卡片上點擊「設定」，並選擇要產生的感測器與開關。你的家電「必須」支援所選的功能。
啟用之前，請參閱各家電類型的文件。

裝置無法使用時，`midea_ac_lan.set_attribute` 和 `midea_ac_lan.send_command` 會傳回錯誤。自動化應等候裝置重新連線後再傳送指令。

### 8.4 自訂

部分家電類型有各自的自訂項目，可用來自訂家電功能。如果你的家電無法正常運作，或顯示的數值異常，可能需要透過自訂來修正。具體的設定資訊請參閱家電文件。

`自訂` 的格式必須是 `JSON`。

如果需要設定多個自訂項目，設定內容必須符合 JSON 格式。

範例

```json
{ "refresh_interval": 15, "fan_speed": 100 }
```

> 是否支援 `自訂`，取決於家電類型。請參閱對應的家電文件。

![Customize](doc/imgs/customize.png)

### 8.5 僅雲端裝置的雲端控制

對於一般 V3 裝置，請使用已綁定該裝置的 App 帳號登入，待區域網路探索完成後選取裝置。預設嘗試區域網路驗證。所有憑證均失敗時，可勾選**雲端控制**並重試，也可在首次新增時直接勾選。請先開啟裝置電源，只有帳號驗證通過且能解析雲端狀態回覆時才會新增。

這樣新增的裝置不儲存區域網路金鑰，所有查詢和支援的控制指令均透過所選雲端服務。要恢復區域網路控制，請移除裝置後重新新增，並取消勾選雲端控制。下述 TLS 裝置選項維持不變。

部分較新的家電（在記錄中標記為 TLS／`udp_version >= 4`，例如 [issue #1168](https://github.com/wuwentao/midea_ac_lan/issues/1168) 中的 0xE3 燃氣熱水器）雖然能完成區域網路握手，但不會透過區域網路回應任何控制或狀態封包；即使是官方 App 也要透過 Midea Cloud 控制它們。僅針對這類裝置，設定表單（`CONFIGURE`）會提供 **雲端控制** 開關。此開關預設關閉，且只對 TLS 裝置顯示。

雲端控制需要主動啟用，已有區域網路裝置繼續使用本機控制。

> ❗ 雲端控制依賴 Midea Cloud 與你的網際網路連線，因此比區域網路控制更慢、更不穩定。請僅對無法透過區域網路控制的家電啟用。

**所有裝置共用一個美的帳號。** 雲端控制與選用的用量感測器（E1 濾網清洗時間、E3 每日報告）共用 `.storage/midea_ac_lan/account.json` 中的登入資訊。檔案內的密碼以明文儲存，請妥善保護此檔案及其備份。

前往 **設定 → 裝置與服務 → Midea AC LAN**，選擇新增項目。即使所有裝置都已設定，也可以在這裡管理雲端帳號。

- **設定雲端帳號**　選擇伺服器，輸入帳號和密碼。登入成功後才會儲存，登入失敗時會保留原有資訊。若要變更帳號本身的密碼，請在官方 App 中操作。
  使用 SmartHome 或 TSmartLife 個人帳號登入時，下一步可保留預設的 **Auto**，或選擇 App「地區」中對應的國家或地區。只有兩次自動查詢都找不到伺服器時，才會使用此選擇。再次選擇**設定雲端帳號**可修改地區或恢復 Auto。
- **移除已儲存的雲端帳號**　確認後，從 Home Assistant 移除共用的登入資訊並清除快取。雲端控制與用量報告將停用，裝置項目、本機金鑰與實體 ID 會保留。
- **僅清除登入快取**　清除探索裝置時使用的暫存登入資訊，保留已儲存的帳號。

儲存或移除帳號時，只會重新載入正在使用雲端控制或報告的項目。僅在區域網路運作的裝置維持連線。提供雲端選項的裝置也不再預填密碼，留空即可保留已儲存的登入資訊。輸入新密碼時，只有通過雲端登入驗證後才會取代共用帳號。

移除帳號後，`account.json` 僅保留移除標記，防止後續升級時還原舊憑證。對於仍在啟動的裝置，Home Assistant 會在初始化完成後重新載入。若記錄顯示重新載入失敗，請手動重新載入對應項目。

**從舊版本升級。** Home Assistant 會將裝置選項中找到的第一個帳號移轉到共用檔案，並移除各裝置個別儲存的登入資訊。如果先前使用過多個帳號，請透過 **設定雲端帳號** 選擇要使用的帳號。

## 9. 偵錯與測試

如需取得偵錯記錄或修改原始碼，請參閱[偵錯與測試](doc/debug.md)。

如果你的 Home Assistant 資料庫增長很快，請參閱[Recorder 資料庫大小與效能](doc/recorder.md)，瞭解如何減少記錄並回收空間。

## 10. 貢獻指南

開發使用 [uv](https://docs.astral.sh/uv/)（不需要 Docker）。安裝 uv 之後：

```shell
git clone https://github.com/wuwentao/midea_ac_lan.git
cd midea_ac_lan
./scripts/setup.sh
```

完整的環境設定、在本機執行 Home Assistant，以及程式碼風格與提交規範，請參閱 [CONTRIBUTING](.github/CONTRIBUTING.md)。[測試指南](doc/testing.md)說明 Home Assistant 的 pytest 測試框架、涵蓋率報告與支援的版本矩陣。

### 10.1 新增裝置

想在本整合中支援一種新的美的家電類型嗎？完整流程的文件，以 `0xD9` 洗烘一體機（[PR #1086](https://github.com/wuwentao/midea_ac_lan/pull/1086)）為主要範例，並以 `0x9B` 烤箱（[PR #1096](https://github.com/wuwentao/midea_ac_lan/pull/1096)）作為第二個、規模更大的範例，涵蓋：將 `midea-lan` 相依套件指向你的函式庫作業以便開發與執行 CI、在 `midea_devices.py` 註冊裝置、選擇每個屬性的平台／`device_class`／`unit`／`translation_key`、新增翻譯檔、撰寫裝置文件，以及開啟 PR：

- [Adding a New Device to the midea_ac_lan Integration](doc/adding-a-new-device.md)
- [为 midea_ac_lan 集成新增一款设备（中文）](doc/adding-a-new-device.zh-Hans.md)

配套函式庫改動尚未發布時，整合 manifest 是 `midea-lan` 唯一執行階段相依來源，CI 與本機初始化都從 `manifest.json` 安裝；`pyproject.toml` 和 `uv.lock` 僅管理開發/測試相依套件。當 `midea-lan` lib PR 尚未合併時，對應的 `midea_ac_lan` 整合 PR 可暫時將 manifest 中的 `midea-lan` 指向你的函式庫 fork／分支，以便立即驗證功能與 CI。lib PR 合併後，將整合 manifest 切換至 `wuwentao/midea-lan@main`（也可一開始就指向上游 `main`）。整合 PR 合併前，manifest 必須是上游 `main` 或正式發布版本，不能保留貢獻者fork分支。lib PR 合併後不會立即發布庫版本，集成 PR 可繼續基於上游 `main` 驗證。維護者會依據已合併的 PR 定期發布整合版本：產生 changelog，將 manifest 中的 `midea-lan` 更新為包含所需改動的正式發布版本，並發布 `midea_ac_lan` release。每個產生的 release 都會在最前面單獨列出 `⚠ BREAKING CHANGES`，GitHub Release note 也從同一個 changelog 區塊提取。

函式庫端的配套指南位於 `midea-lan` 儲存庫：[Adding a New Device Type](https://github.com/wuwentao/midea-lan/blob/main/docs/adding-a-new-device.md)。

裝置的 Lua 協定檔案收錄在 [`midea-lua`](https://github.com/wuwentao/midea-lua)。如果找不到你家電的協定，請使用 [`midea-lua` README](https://github.com/wuwentao/midea-lua#download-files) 中說明的 `midea-lan` 下載指令，將檔案貢獻到該處，並在你的 `midea-lan` Pull Request 中附上連結。

## 11. 贊助本專案

如果這個專案對你有幫助，歡迎贊助專案的持續開發、日常維護與社群支援。

<p>
  <a href="https://buymeacoffee.com/wuwentao"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="40"></a>
  <a href="https://www.paypal.me/wuwentao2000"><img src="https://www.paypalobjects.com/webstatic/mktg/Logo/pp-logo-200px.png" alt="PayPal" height="40"></a>
</p>

## 12. 統計

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/wuwentao/midea_ac_lan/stats/charts/downloads-by-version-dark.svg">
  <img alt="各 release 版本的下載量" src="https://raw.githubusercontent.com/wuwentao/midea_ac_lan/stats/charts/downloads-by-version-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/wuwentao/midea_ac_lan/stats/charts/stars-dark.svg">
  <img alt="GitHub star 數量隨時間變化" src="https://raw.githubusercontent.com/wuwentao/midea_ac_lan/stats/charts/stars-light.svg">
</picture>
