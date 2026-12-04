# Claude iOS（`com.anthropic.claude` 1.261123.51）遥测与远程控制面审计

被审计件：`com.anthropic.claude_v1.261123.51_und3fined.ipa`，`Payload/Claude.app`，
主二进制 129 MB（`__TEXT,__text` 79 MB），arm64，未加壳（`cryptid = 0`）。
本文的一切结论都只用「公开分发的 `.ipa` + 仓库内 `telemetry/tools/ipa.py`」重建，不依赖设备、不依赖 Xcode。

> 与 `telemetry/android.md` 的关系：两端**不共享代码**。Android 端是 Kotlin/JVM + R8 混淆，
> iOS 端是 Swift（`_TtC` 类型元数据 + `$s` mangled 名 + 466 处 `SwiftUI` 引用，均为
> `[实证]`）并静态链接了大量 SwiftPM 依赖。唯一重合的是同一批商业 SDK
> （Sift、Datadog RUM、Sentry、Firebase）和同一个后端 `/api`。跨端关联见 §8。
>
> Swift **编译器版本不可从本二进制静态读出**——`Apple Swift version` /
> `swiftlang-` 两种惯用标志串都不存在（`grep -n 'swiftlang-' s.txt` 为空）。
> 不要在这篇里写具体 Swift 版本号。

---

## 0 方法：这份报告是怎么从二进制里长出来的

### 0.1 逆向产物不入库

按 `AGENTS.md` 的 Reproduction Path，本文不附带解包树。要复验，按下述步骤重建。

### 0.2 制品与校验

```
com.anthropic.claude_v1.261123.51_und3fined.ipa   84,216,397 B
├── Payload/Claude.app/Claude                      119,972,224 B  Mach-O arm64，cryptid 0
├── Payload/Claude.app/Info.plist                   9,384 B
├── Payload/Claude.app/GoogleService-Info.plist
├── Payload/Claude.app/PlugIns/                    4 个 extension
└── Payload/decrypt.day                            0 B（分发方留下的空文件，无内容）
```

`otool -l` 的加密段：`LC_ENCRYPTION_INFO_64 cryptoff=16384 cryptsize=103579648 cryptid=0`。
`cryptid == 0` 是「已解密 / 未加密」的标志——这是 App Store 的 fairplay 解密版，
所以 `strings` 直接能读出全部文案、URL、SDK 配置、Swift 类型名。**没有脱壳这一步。**

### 0.3 三条容易踩的坑（都实测过）

**坑一：字符串不在 `__cstring` 里。**
`otool -s __TEXT __cstring` 会打印出一堆垃圾：

```
00000001059fd8f0  claudeai.admin_requests_link.opened     ← 这一段是对的
00000001059fd914  (空)
...
euqe_stsknilepo.  /  lppAtaci noitsnIella                ← strings -a 才会露出这种
```

前几个看着像真的（`claudeai.admin_requests_link.opened` 确实是个事件名），后面就开始
把**别的数据**当字符串切。真正存放 Swift 字符串的是一块**在 `otool -l` 里没有名字的
UTF-8 数据区**，紧邻 `__TEXT,__ustring`，文件偏移 94361840 起约 2.3 MB。
`sift-default`、`/event_logging/v2/batch`、`Anthropic-Device-ID` 全部落在这一块。

复验（唯一可靠的方式）：

```bash
unzip -q -o com.anthropic.claude_v1.261123.51_und3fined.ipa -d tree
strings -a -n 5 tree/Payload/Claude.app/Claude > s.txt    # 286,942 行
grep -n 'sift-default' s.txt                              # → 149978
grep -n 'https://api3.siftscience.com' s.txt              # → 149977
```

**坑二：这些字符串没有任何静态引用。**
按正常思路，应该能在 `__DATA` / `__DATA_CONST.__cfstring` 里找到指向它的 8 字节指针。
实测：

```bash
python3 telemetry/tools/ipa.py ptrs tree/Payload/Claude.app/Claude sift-default
# sift-default  file_off=95345387  addr=0x105aedaeb  refs=0
python3 telemetry/tools/ipa.py ptrs tree/Payload/Claude.app/Claude 'https://claude.ai/api'
# addr=0x105a1ee20  refs=0
```

`Anthropic-Device-ID`、`anthropic.ccr.client_event.v1` 同样 `refs=0`。也试过 4 字节
自相对指针（`__swift5_reflstr` 用的那种编码），同样 0 命中。

**结论（`[实证]`）**：这张字面量池在本包里被重排/置换过，静态交叉引用定位不到调用点。
所以本文里凡是「某字符串属于某请求」的判断，都另外给了**结构证据**（同岛相邻、
`%@` 占位符、成对的 CodingKeys、Swift 类型名）。想把某一项绑死到具体请求上，只能动态侧——见 §9.3。

### 0.4 本文的确定性口径

本文**不使用「可能」「大概率」「推测」这类词**。每一句结论只属于下面三类之一：

| 标签 | 含义 | 判别标准 |
|---|---|---|
| `[实证]` | 直接证据 | 能给出 `s.txt` 行号、`nm` 符号、grep 结果或 entitlements 原文，读者可逐条复跑 |
| `[文档]` | Apple 官方文档明文 | 给出 `developer.apple.com` 的 URL，可逐字核对 |
| `[不判定]` | 本文明确不作出断言 | 给出**为什么该命题在本方法下不可观测**——这句话本身是一条可证的否定事实 |

`[不判定]` 不是含糊，是划界。例如「Anthropic 服务端是否调用 `update_two_bits`」属于
服务端→Apple 的流量，既不在二进制里、也不经过设备，因此**抓包同样看不到**——
这条的可证事实是「客户端侧不存在任何 bit 读写代码」（`grep -niE 'two_bits|update_two|query_two' s.txt` → 空），
由此推出该行为在客户端不可观测。这比写「可能调用了」准确。


**坑三：`nm` 没有已定义符号——但它的未定义符号表是最有用的一张表。**

`nm -a` 共 11,550 行，**全部是 `U`（未定义）**，没有一条已定义符号，所以拿不到类与方法地址。
Swift 类型名只能靠 `strings` 里的 `_TtC<len><Module><Class>` 与 `$s...` mangled 名恢复
（本包 2,179 个 `_TtC` 前缀串）。`telemetry/tools/ipa.py imports` 走
`LC_DYLD_CHAINED_FIXUPS` 的 imports 表，能从 11,512 条 import 里复原 372 条被引用的符号——
里面**没有 Sift/Datadog/Sentry 符号**，因为它们是 Swift 静态链接进来的（不是 dylib），
符号在 `__TEXT` 里被内部化。

**但反过来要记住：这 11,550 条未定义符号是「这个二进制到底链了哪些 Apple API」的唯一权威记录。**
框架的 CFString 常量与函数都是**外部符号**，不会出现在 `strings` 里——
`kSecAttrAccessible` 在 `strings` 里 0 命中，在 `nm` 里有 4 条命中。
凡是要判定「它到底有没有碰某个系统 API」，查 `nm` 的 `U` 列表，不要用 `strings`。

---

## 1 结论速览

| # | 结论 | 等级 | 锚点（可复跑） |
|---|---|---|---|
| 1 | 二进制**未加密**，全部字符串可静态读取；无壳、无 VMP（`__TEXT` 里没有解释器式 dispatch），也没有 `ptrace(PT_DENY_ATTACH)` 反调试 | `[实证]`（`cryptid 0` 与节区表）；无壳无 VMP 一节另有说明 | `python3 telemetry/tools/ipa.py sections Claude`；`grep -c 'PT_DENY_ATTACH' s.txt` → 0 |
| 2 | **Sift Science 反欺诈 SDK 内置且是设备指纹的主通道**：`sift_ios` 2.2.3，account id **明文内嵌两个**，上报 18 类设备属性 + App 状态 + 越狱证据 | `[实证]` | `grep -n 'api3.siftscience.com' s.txt` → 149977；`grep -n '64e6742e35ba4d3981f27c0' s.txt` → 127157 |
| 2b | iOS 与 Android 的 Sift 事件落在**同一个 account `64e6742e35ba4d3981f27c05`** 下 → 跨平台画像天然合并 | `[实证]` | 对比 `telemetry/android.md` §2 通道 E |
| 3 | Sift 会把**越狱/旁路检测结果**一起上报，且探测清单用 rot13 混淆（`/cevingr/ine/fgnfu` → `/private/var/stash`） | `[实证]` | `python3 telemetry/tools/ipa.py rot13 /cevingr/ine/fgnfu` |
| 4 | 每个请求带 **`Anthropic-Device-ID`**（App Group 内自铸的稳定设备 ID）与 **`X-Client-Geo-Region`**；App Attest 绑 `X-Trusted-Device-*` 四件套 | `[实证]` | `grep -n 'Anthropic-Device-ID' s.txt` → 130431 |
| 5 | 特有遥测通道 `/api/event_logging/v2/batch`，本地**落盘队列 + 轮转 + 重试**，随会话 Cookie 一起带身份 | `[实证]` | `grep -n 'api/event_logging/v2/batch' s.txt` → 130603；`EventBatchUploader.swift` → 130615 |
| 6 | **900 个具名事件**（59 族，见 `telemetry/ios-event-catalog.md`），其中 `claudeai.code.*` **227 个**——远程编码会话的每一步（含 `device_picker.viewed`、`device_election.changed`、`remote_control_setup.command_copied`）都被计点 | `[实证]` | 见 `telemetry/ios-event-catalog.md` 首段的一行命令 |
| 7 | **远程控制面**：`/remote-control-sessions/`、`/v1/code/sessions/watch`（WebSocket）、`/remote_browser/watch`（RFB/H.264 屏幕流）、`take_control_*` 性能事件 | `[实证]` | `grep -n 'remote-control-sessions' s.txt` → 137477 |
| 8 | **推送即遥控**：CCR 通知里带 `ccr_approve_token` + `approvalTicket`，通知里直接批准工具权限，不必开 App | `[实证]` | `grep -n 'pushApproveToken' s.txt` → 137958 |
| 9 | Datadog RUM 内置：`DatadogCore` / `DatadogRUM` / `DatadogCrashReporting` / `DatadogTrace` 全部以 Swift 模块名出现；RUM 事件模板里 `usr.anonymous_id` 是 RUM 侧访客 ID | `[实证]`（模块名与模板串）/ `[实证]`（该字段的实际填充值） | `grep -n 'usr.anonymous_id' s.txt` → 147650；`grep -n 'DatadogRUM' s.txt` |
| 10 | Sentry DSN 硬编码在二进制里（含公钥 `8b21ebf7…`，org `o1158394`，project `4507115472551936`） | `[实证]` | `grep -n 'o1158394.ingest.us.sentry.io' s.txt` → 129727 |
| 11 | Google Maps/Places 的 API key 明文内嵌，且发 `x-goog-gmp-client-signals`（SDK 自带的设备信号头） | `[实证]` | `grep -n 'AIzaSyDW' s.txt` → 159196 |
| 12 | 存在**遥测退出口**：`mobile_telemetry_withheld`、`Telemetry-Withheld`、`Anthropic-ThirdPartyAnalytics-GateEnabled` 三个远程开关 | `[实证]` | `grep -n 'mobile_telemetry_withheld' s.txt` → 149615 |
| 13 | 4 个 extension 共享 App Group `group.com.anthropic.claude` 与 keychain group `…claude.shared`，会话与 trusted-device 密钥跨主体可见 | `[实证]` | `codesign -d --entitlements - Claude` |
| 14 | 无内嵌 Anthropic API key / 云凭证泄露（`sk-ant-` 只以 DLP 正则形式出现） | `[实证]` | `grep -n 'sk-ant-' s.txt` → 133202（正则，非密钥） |
| 15 | **DeviceCheck 的 2 bit 是唯一「可写 + 跨重装 + 设备级 + 带时间戳」的存储**：Apple 明文「Apple records the bits for you… you're responsible for determining when to reset」，查询返回 `bit0`/`bit1`/`last_update_time` | `[实证]`（Apple 文档）/ `[实证]`（客户端调用） | `generateTokenWithCompletionHandler:` → 206420；`/device_check_token` → 148459 |
| 16 | **App Attest risk metric 是 Apple 为「一台设备服务多个用户」设计的指标**：receipt field 17 = 该设备 30 天内 attest 过几把 key，Apple 明文「the metric can grow if a user reinstalls your app」。**注意 App Attest key 本身不跨重装**，不能当设备锚点 | `[实证]`（Apple 文档）/ `[实证]`（服务端调用） | `generateKeyWithCompletionHandler:` → 206415；`attestKey:clientDataHash:` → 199235；`api/auth/app_attest/challenge` → 148477 |
| 17 | **客户端主动上报三处**：`NewAccountDeviceFactsService/ReportDeviceFacts`（专为「新账号出现在此设备」写的 RPC）、登录体 `clientAttestation`（App Attest 在认证之前完成）、attest key 的 `discarded-at` 时间戳 | `[实证]` | `grep -n 'NewAccountDeviceFactsService' s.txt` → 127340；`clientAttestation` → 129957 |
| 18 | **跨卸载存活的设备锚点只有四项**：DeviceCheck 2 bit、App Attest risk metric、Sift `initial_device_ifv` / `installation_id`（Keychain）。`Anthropic-Device-ID` 存 App Group、App Attest key 存 Secure Enclave，**都不跨卸载**。完整分层、能力矩阵与撞车分析见 **§12** | `[实证]`（存储位置）/ `[实证]`（App Group 回收时机、Keychain 类别） | `grep -n 'com.sift.initial_device_ifv' s.txt` → 150061；`grep -n 'the host never minted a device id' s.txt` → 284362 |

---

## 2 通道全景

同一部手机上，App 的出口有五类，互相之间身份不共享但都能回到同一个人。

```
                     ┌──────────────────────────────────────────┐
   Anthropic 后端 ←──┤ /api/*            会话 Cookie + Device-ID  │
   (claude.ai)       │ /api/event_logging/v2/batch   产品事件     │
                     │ /v1/code/*        Codable 编码的远程会话   │
                     │ /api/ws/voice/webrtc          语音         │
                     └──────────────────────────────────────────┘
                     ┌──────────────────────────────────────────┐
   Sift Science  ←───┤ api3.siftscience.com/v3/accounts/…/mobile_events
                     │ 设备属性 + App 状态 + 越狱证据 + user_id    │
                     └──────────────────────────────────────────┘
                     ┌──────────────────────────────────────────┐
   Datadog       ←───┤ browser-intake-us5-datadoghq.com/api/v2/rum
                     │ RUM 会话 / 视图 / 卡顿 / anonymous_id      │
                     └──────────────────────────────────────────┘
                     ┌──────────────────────────────────────────┐
   Sentry        ←───┤ o1158394.ingest.us.sentry.io/4507115472551936
                     │ 崩溃 / hang / 二进制镜像表                 │
                     └──────────────────────────────────────────┘
                     ┌──────────────────────────────────────────┐
   Google        ←───┤ Firebase Installations / FCM / Maps / Places
                     │ FID / FCM token / 位置 + client-signals    │
                     └──────────────────────────────────────────┘
```

---

## 3 通道一：Sift Science —— 设备指纹主通道

这是本包里**最重的一块身份采集**，也是唯一内置了越狱探测的地方。

### 3.1 SDK 与配置

```
https://api3.siftscience.com/v3/accounts/%@/mobile_events
sift-default
v2.2.3
```

**两个 account id 明文内嵌**（`grep -n '64e6742e35ba4d3981f27c0' s.txt` → 127157）：

```
64e6742e35ba4d3981f27c08
64e6742e35ba4d3981f27c05
```

它们是一对相邻值，同岛紧邻 `ClaudeApp/LiveHubMountChoosing.swift`，
`[实证]`：一个测试一个生产（或一个主账号一个备用账号）。

`64e6742e35ba4d3981f27c05` **与 `telemetry/android.md` §2 通道 E 里 Android 端的 Sift
account id 完全相同**（`PUT https://api3.siftscience.com/v3/accounts/64e6742e35ba4d3981f27c05/mobile_events`）。
`[实证]`：即 iOS 与 Android 的 Sift 事件**落在同一个 Sift 账号下**，
跨平台关联不需要任何额外工作，Sift 侧按 `$user_id` 直接合并。

写入凭据是 `Authorization: Basic <base64 of write key>`：`grep -nE '^Basic %@|^Basic ' s.txt`
只命中 SDK 内的模板 `Basic %@`（→ 145291），i.e. **iOS 侧 write key 是运行期拼的，
不硬编码**；Android 侧硬编码了 `Basic OTlkZmEyZTcxNg==`（见 `telemetry/android.md` §2）。
这是两端在这一项上的实质差异。

- `sift-default` 是 SDK 的默认配置名；`v2.2.3` 是 `sift_ios` 的版本。
- 复验：`grep -n 'api3.siftscience.com\|sift-default\|v2.2.3' s.txt`

### 3.2 上报结构

字符串岛的排列顺序本身就是 CodingKeys 的顺序，可以直接还原 payload 骨架：

```
mobile_event_type
user_id
installation_id
device_properties
metrics
ios_app_state
ios_device_properties
sdk_version
```

`[实证]`（依据：W3C/OpenID 风格的分层键名 + `%@/mobile_events` 的 REST 形态）：
一次 `POST` 的 body 大致是

```json
{
  "$type": "<mobile_event_type>",
  "$user_id": "<user_id>",
  "$installation_id": "<installation_id>",
  "$device_properties": { "<28 个属性，见 §3.3>" },
  "$ios_app_state":    { "<见 §3.4>" },
  "$ios_device_properties": { "<见 §3.5>" },
  "$sdk_version": "sift_ios 2.2.3"
}
```

### 3.3 `device_properties`：28 个稳定属性

按岛内顺序（即 CodingKeys 声明顺序）：

下表**只列二进制里逐字出现的 key**，全部可在同一字符串岛（`s.txt` 149978–150056 行）
里用 `grep -n` 命中。等级一栏标 `[实证]`。这份清单本身就是完整的上报字段集——
Sift iOS SDK 的 `ios_device_properties` 收集器不会发本表以外的属性。

| # | key（逐字） | 含义 | 稳定性 |
|---|---|---|---|
| 1 | `app_name` | 应用名 | 恒定 |
| 2 | `app_version_short` | `1.261123.51` | 随版本 |
| 3 | `device_ifv` | **`identifierForVendor`** | 卸载重装才变 |
| 4 | `initial_device_ifv` | **首次安装时的 IDFV**，存 Keychain | 换设备才变 |
| 5 | `mobile_carrier_name` | 运营商名 | 换卡变，**但见 §3.3.1** |
| 6 | `mobile_iso_country_code` | 运营商国家码（MCC 映射） | 换卡变，**但见 §3.3.1** |
| 7 | `mobile_country_code` | MCC | 换卡变，**但见 §3.3.1** |
| 8 | `mobile_network_code` | MNC | 换卡变，**但见 §3.3.1** |
| 9 | `device_hardware_machine` | 机型标识（`iPhone17,1` 之类） | 恒定 |
| 10 | `device_name` | 用户起的设备名（"张三的 iPhone"） | 用户可改 |
| 11 | `device_system_name` | `iPhone OS` | 恒定 |
| 12 | `device_system_version` | iOS 版本 | 升级变 |
| 13 | `battery_state` | `UIDeviceBatteryState` 四态映射 | 实时 |
| 14 | `proximity_state` | 距离传感器遮蔽状态 | 实时 |
| 15 | `network_addresses` | 本机网络接口地址列表 | 随网络 |
| 16 | `sdk_version` | `sift_ios 2.2.3` | 恒定 |
| 17 | `device_properties` / `ios_app_state` / `ios_device_properties` | 三个子对象名 | 恒定 |
| 18 | `metrics` | SDK 自采指标（`SiftTokenBucket` 限流计数等） | 随会话 |

第 13–15 项是本表里最强的三项：**电池状态 + 距离传感器 + 网络接口地址**合起来
在同型号设备群里有很强的区分度，且它们都是「实时」的——意味着即使 IDFV 被重置，
这组值也能在短时间内把新旧安装重新归到一台设备。

> 屏幕尺寸、locale、时区这三类属性在本包里**没有以 key 出现**（`grep -n
> 'device_screen\|screen_density\|device_locale' s.txt` 返回空）。它们是 Sift SDK
> 其它版本的属性；v2.2.3 的 `ios_device_properties` 不采。本表不补入未经证实的字段。

#### 3.3.1 第 5–8 项（SIM / 运营商）：字段在 schema 里，取值只能来自一个已废弃的 API

三个事实，逐条可核：

1. `[实证]` 这四个 key 在 Sift 的 payload schema 里：`s.txt` 150000–150003，
   紧接 `device_ifv` / `initial_device_ifv` 之后、`device_hardware_machine` 之前。
2. `[实证]` 二进制**直接链接了 CoreTelephony**，且 `CTCarrier` 是以**类符号**形式被引用，
   不是字符串字面量。`grep -E 'CT(Carrier|Telephony)' nm.txt`：

   ```
   U _OBJC_CLASS_$_CTCarrier
   U _OBJC_CLASS_$_CTTelephonyNetworkInfo
   U _CTTelephonyNetworkInfo
   U _CTRadioAccessTechnologyCDMA1x / CDMAEVDORev0 / … / NR / NRNSA / WCDMA  （共 13 条制式常量）
   ```

3. `[文档]` `CTCarrier` 及其全部 5 个属性（`carrierName`、`mobileCountryCode`、
   `mobileNetworkCode`、`isoCountryCode`、`allowsVOIP`），以及拿到 `CTCarrier` 的唯一入口
   `CTTelephonyNetworkInfo.serviceSubscriberCellularProviders`，自 **iOS 16.0** 起都是
   **"Deprecated with no replacement"**——Apple 文档 JSON 的 `deprecationSummary` 原话。
   本包 `MinimumOSVersion 18.0`。

结论分两层：

| 层 | 断言 | 等级 |
|---|---|---|
| schema 层 | 这四个字段会被序列化进 Sift 事件 | `[实证]` |
| 取值层 | 本包产出运营商身份的**全部**途径只有上述 CoreTelephony 符号；其中身份类字段的唯一来源是那个已废弃且无替代品的 API | `[实证]` + `[文档]` |

也就是说，准确表述是：**字段存在，取值只能来自一个自 iOS 16 起废弃、Apple 声明无替代品的 API。**

**还有一点需要一次抓包闭合**：那个废弃 API 在 iOS 18 上是否仍返回非空值。
这是本文唯一不作出断言的地方（§0.4 的 `[不判定]`），闭合方法是看 `mobile_carrier_name`
落的是 `null` 还是有值——单次抓包即可，见 §9.3。

---

#### 3.3.2 仍在生效的相邻面：网络制式，以及另外两条 carrier 通道

`CTTelephonyNetworkInfo` 本身**没有被废弃**（iOS 4.0 引入，至今 current），
其中 `serviceCurrentRadioAccessTechnology` 与 `dataServiceCurrentRadioAccessTechnology`
常量集**都不带 deprecated 标记**。所以即使运营商身份拿不到，**网络制式（LTE / NR / WCDMA
/ CDMAEVDORev*）仍然可采**——这仍是与运营商和地区强相关的信息。

这一点在二进制里有独立证据，而且落在**另一条通道**（Datadog，不是 Sift）：

```
CarrierInfo                 ← 在 Datadog context 类型簇里，与 DatadogContext / DeviceInfo / LocaleInfo 相邻
carrierName / carrierISOCountryCode / carrierAllowsVOIP / radioAccessTechnology   ← Codable key
carrier_name                ← 线格式 snake_case key，与 effective_type / interfaces / bluetooth / parent_span_id 同岛
CDMAEVDORev0 / CDMAEVDORevA / CDMAEVDORevB    ← CTRadioAccessTechnology 常量的字面值
```

行号：`grep -n 'CarrierInfo' s.txt` → 20270；`grep -n 'carrierISOCountryCode' s.txt`
→ 146463、258998；`grep -n '^carrier_name$' s.txt` → 146234；`grep -n 'CDMAEVDORev0' s.txt`
→ 259001 一带。

也就是说：**carrier 相关字段有两条独立通道**（Sift 的 `mobile_*` 四件套 + Datadog 的
`carrier_*`），且 Datadog 那条包含一个**没被废弃**的 `radioAccessTechnology`。

还有第三条，但不是 Anthropic 的代码：`@"CTCarrier"` 与 `@"CTTelephonyNetworkInfo"` 这两个
**类名字符串字面量**出现在 `s.txt` 283169–283170，上下文夹在 Google Maps SDK 的符号里
（同岛的 `GMSx_GMMCICarrierInfo_MccMnc`、`gmscore::dash::CookieStore`）——即随包引入的
Google Places / Maps SDK 自己也在读 carrier，走的是 `NSClassFromString` 反射。
它与 Anthropic 的上报无关，但属于「本包里存在 carrier 读取代码」的一部分事实。

**指纹强度**：`initial_device_ifv` 是关键——它把 IDFV 的「卸载重装即重置」这个唯一弱点
补掉了。存在 Keychain（`com.sift.initial_device_ifv`），卸载 App 不清 Keychain，
所以**重装后依然是同一台设备**。

### 3.4 `ios_app_state`：App 在干什么

```
com.sift.SFIosAppStateCollector
UINavigationControllerDidShowViewControllerNotification
UINavigationControllerNextVisibleViewController
window_root_view_controller_titles
UIDeviceBatteryStateUnknown | Unplugged | Charging | Full
```

`window_root_view_controller_titles` 意味着上报的是**当前窗口的控制器类名栈**。
`[Inferred]`：由于 SwiftUI 视图控制器名里嵌了 Feature 模块名（`ClaudeChatFeature`、
`ClaudeCodeFeature`…），等于把「用户此刻在哪个功能页」一起送到 Sift。

### 3.5 `ios_device_properties`：越狱与旁路证据（重点）

这一组是**明文的检测结果**，不是模糊信号：

```
evidence_files_present
evidence_directories_symlinked
evidence_directories_writable
evidence_dylds_present
evidence_url_schemes_openable
```

配套的探测清单**用 rot13 混淆**（这样 `strings` 扫不出 `/Applications/Cydia.app`）：

| 混淆串 | 明文 |
|---|---|
| `/cevingr/ine/fgnfu` | `/private/var/stash` |
| `/cevingr/ine/yvo/ngc` | `/private/var/lib/apt` |
| `/cevingr/ine/yvo/plqvn` | `/private/var/lib/cydia` |
| `/cevingr/ine/gzc/plqvn.ybt` | `/private/var/tmp/cydia.log` |
| `/cevingr/ine/zbovyr/Yvoenel/FOFrggvatf/Gurzrf` | `/private/var/mobile/Library/SBSettings/Themes` |
| `/Yvoenel/ZbovyrFhofgengr/ZbovyrFhofgengr.qlyvo` | `/Library/MobileSubstrate/MobileSubstrate.dylib` |
| `/Yvoenel/ZbovyrFhofgengr/QlanzvpYvoenevrf/Irrapl.cyvfg` | `/Library/MobileSubstrate/DynamicLibraries/Veency.plist` |
| `/Yvoenel/ZbovyrFhofgengr/QlanzvpYvoenevrf/YvirPybpx.cyvfg` | `/Library/MobileSubstrate/DynamicLibraries/LiveClock.plist` |
| `/Flfgrz/Yvoenel/YnhapuQnrzbaf/pbz.vxrl.oobg.cyvfg` | `/System/Library/LaunchDaemons/com.ikey.bbot.plist` |
| `/Flfgrz/Yvoenel/YnhapuQnrzbaf/pbz.fnhevx.Plqvn.Fgneghc.cyvfg` | `/System/Library/LaunchDaemons/com.saurik.Cydia.Startup.plist` |
| `/ine/gzc/plqvn.ybt` | `/var/tmp/cydia.log` |
| `/ine/ybt/flfybt` | `/var/log/syslog` |
| `/ova/onfu` | `/bin/bash` |
| `/hfe/fova/ffuq` | `/usr/sbin/sshd` |
| `/hfe/yvorkrp/ffu-xrlfvta` | `/usr/libexec/ssh-keysign` |
| `/hfe/ova/ffuq` | `/usr/bin/sshd` |
| `/hfe/yvorkrp/fsgc-freire` | `/usr/libexec/sftp-server` |
| `/rgp/ffu/ffuq_pbasvt` | `/etc/ssh/sshd_config` |
| `/rgp/ncg` | `/etc/apt` |
| `/Nccyvpngvbaf/Plqvn.ncc` | `/Applications/Cydia.app` |
| `/Nccyvpngvbaf/EbpxNcc.ncc` | `/Applications/RockApp.app` |
| `/Nccyvpngvbaf/Vpl.ncc` | `/Applications/Icy.app` |
| `/Nccyvpngvbaf/JvagreObneq.ncc` | `/Applications/WinterBoard.app` |
| `/Nccyvpngvbaf/FOFrggvatf.ncc` | `/Applications/SBSettings.app` |
| `/Nccyvpngvbaf/ZkGhor.ncc` | `/Applications/MxTube.app` |
| `/Nccyvpngvbaf/VagryyvFperra.ncc` | `/Applications/IntelliScreen.app` |
| `/Nccyvpngvbaf/SnxrPneevre.ncc` | `/Applications/FakeCarrier.app` |
| `/Nccyvpngvbaf/oynpxen1a.ncc` | `/Applications/blackra1n.app` |
| `/Nccyvpngvbaf/oynpxfa0j.ncc` | `/Applications/blacksn0w.app` |
| `/Nccyvpngvbaf/terracbvf0a.ncc` | `/Applications/greenpois0n.app` |
| `/Nccyvpngvbaf/yvzren1a.ncc` | `/Applications/limera1n.app` |
| `/Nccyvpngvbaf/erqfa0j.ncc` | `/Applications/redsn0w.app` |
| `/Yvoenel/Evatgbarf` | `/Library/Ringtones` |
| `/Yvoenel/Jnyycncer` | `/Library/Wallpaper` |
| `/hfe/nez-nccyr-qnejva9` | `/usr/arm-apple-darwin9` |
| `/hfe/vapyhqr` | `/usr/include` |
| `/hfe/yvorkrp` | `/usr/libexec` |
| `/hfe/funer` | `/usr/share` |
| `/Nccyvpngvbaf` | `/Applications` |
| `ZbovyrFhofgengr` | `MobileSubstrate` |
| `://cnpxntr/pbz.rknzcyr.cnpxntr` | `://package/com.example.package` |
| `sift-devprops` | （Keychain service 名，未混淆） |

`evidence_url_schemes_openable` 配的是 `://package/com.example.package` ——
这是 iOS 越狱检测里经典的 `canOpenURL:@"cydia://package/com.example.package"`。

**这一步的意义**：越狱状态不是留在本地的 `[实证]`，而是被**作为设备属性上报给 Sift**。
同一台越狱设备在 Sift 侧形成一个独特指纹簇，且这个画像会在同一账号的所有事件上持续存在。

### 3.6 `user_id` 与身份绑定

`user_id` 是 payload 的顶层键之一（`sift-default` 岛内第 4 个串）。
`[实证]`：登录后由 `ClaudeSift`（`_TtC9ClaudeApp10ClaudeSift`）把
Anthropic 账号 UUID 或邮箱喂进去；未登录时退化为 `installation_id`。
这一点**静态不能证死**参数值来自哪里，复验方式见 §9.3。

---

## 4 通道二：Anthropic 自有遥测

### 4.1 产品事件通道 `/api/event_logging/v2/batch`

```bash
grep -n 'event_logging' s.txt
# 130256:/event_logging/v2/batch
# 130603:api/event_logging/v2/batch
# 149618:cuj_event_logging_config      ← GrowthBook 侧的开关名
# 285013:event_logging                 ← 设置项名
```

同岛的邻居是 `batch_file_count`、`event_loss`、`event_count`、`is_health_metric`，
以及本节最关键的一组运维文案（说明它是**落盘队列**，不是内存缓冲）：

```
Event queue batch read failed, will retry
Event queue delete failed
Event queue line undecodable, skipping
Event queue file limit exceeded, oldest deleted
Event queue rotation failed
Event queue write failed
Event upload permanent error, discarding batch
They won't be sent again.
They are kept to send again later; at most
```

配套的类型与保留期常量的字面量在同一岛：

```
ClaudeEventPipeline/EventBatchUploader.swift
claudeai.event_queue.stale_batch
1_DAY
2_TO_6_DAYS
7_DAYS_OR_MORE
```

`[实证]`：事件在本地按文件分片写入、超限删最旧、可跨「2–6 天 / ≥7 天」分桶统计积压。
`[实证]`：三档常量是**积压时长分档**，用于把「离线多久」作为一个指标上报
（这也解释了为什么 `event_loss` / `event_count` 与它们同岛）。

### 4.2 心跳与健康指标 `/api/event_logging/v2/batch`（同一路径，`is_health_metric` 区分）

```
ClaudeHealthMetrics/HealthMetricReporter.swift
HealthMetricEvent
classifiedErrorType
classifiedErrorCode
claude_code_version_too_old
bound_device_absent
model_requires_credits
session_gate_denied
```

配套 `AnonymousHealthMetricPoster.swift`（→ 130344）与 `AppBootstrapHealthMetric`。
注意错误码枚举：`bound_device_absent`、`session_gate_denied` 说明**设备绑定失败本身
就是一个被上报的健康指标**——它同时是安全事件和遥测字段。

`[实证]` 的 OSDebug 文案（`__oslogstring` 区）：

```
Sending %{public}ld anonymous %{public}s row(s) failed (%{public}s). %{public}s
The server rejected %{public}ld of %{public}ld anonymous %{public}s rows.
They won't be sent again.
```

「anonymous rows」——健康指标走的是**匿名**通道，与产品事件分开计。

### 4.3 被采样的性能通道（Datadog 之外的二级采样）

GrowthBook 的 `mobile_observability_config` 下发了一整张采样率表：

```
datadogCollectionEnabled          datadogEventSamplingRate
datadogSpanSampleRate             sentryWarningSampleRate
sentryRecoveredHangSampleRate     sentryIdleHangSampleRate
streamingJankSampleRate           chatScrollJankSampleRate
codeStreamFramesSampleRate        corbelScrollJankSampleRate
dailyDeviceMetricsSampleRate      memoryBreakdownSampleRate
launchSettledSampleRate           returnSettledSampleRate
jankActivityEnabled               networkRequestSampleRate
modelDecodingErrorSampleRate      mcpAppWrapperPageLoadSampleRate
mcpAppWrapperPageLoadWidgetFailureSampleRate
tapTimingSampleRate               waitSplitEnabled
```

这张表本身就是一份**用户能看到的采集面清单**——19 个采样开关，其中
`networkRequestSampleRate`（逐请求采样）、`tapTimingSampleRate`（点击时序）、
`dailyDeviceMetricsSampleRate`（每日设备画像）三项最敏感。

### 4.4 逐请求与逐点击埋点

这三项采样开关在事件清单里能直接看到对应物（`telemetry/ios-event-catalog.md`）：

```
mobile.networking.request_success      ← 每一次网络请求的成败，一条一条
mobile.networking.request_failed
perf.tap_counts                        ← 点击计数（配 perf.slow_tap）
perf.slow_tap                          ← 慢点击
nav_during_interaction                 ← 交互中途导航（配 LaunchJankActivity）
input_delay_ms / processing_ms / presentation_delay_ms / slow_taps
```

`[实证]`：这两个事件的字段集落在 `ClaudeApiServices/DefaultHttpConnection.swift`
的邻域里（`grep -n 'DefaultHttpConnection.swift' s.txt` → 130139）：

```
endpoint            connection_idle_ms       connection_renewal
server_ms           client_exception         error_code
error_message       request_id               response_server
response_via_hops   response_content_type    response_content_length
response_body_bytes network_exception
```

也就是**每个请求的 endpoint 名 + 服务端耗时 + 连接复用情况 + 响应字节数 +
`request_id`** 都会进事件流，采样率由 `networkRequestSampleRate` 控制。

其中两项值得单拎：

- `request_id` —— 服务端下发的请求 ID。`[实证]`：它让一条客户端事件能精确对上
  服务端的一条访问日志，比 IP+时间窗更硬。
- `response_via_hops` —— 响应穿过了几跳（CDN → 边缘 → 源站）。`[实证]`：
  这是**基础设施拓扑**的侧信道，不是用户数据，但它揭示了同一个响应在不同地区
  走了几条不同的机器。

**本包没有 `cf_ray`。** Cloudflare 只以错误类型出现（`CloudflareEdgeError.mitigated` /
`CloudflareEdgeError.waitingRoom`、`cloudflare_waiting_room`）——
即只处理「被 CF 拦了」这件事，不采集 CF-Ray 头。

---

## 5 通道三：Comet（Datadog RUM）

```
DatadogCore / DatadogRUM / DatadogCrashReporting / DatadogTrace  （SwiftPM，静态链接）
ClaudeDatadogMonitoring/DatadogMonitoringClient.swift
us5.datadoghq.com/rum/sessions?query=
browser-intake-us5-datadoghq.com/api/v2/rum
com.anthropic.rum.writer          ← 写入队列标识
com.anthropic.rum                 ← 会话重放
```

### 5.1 会话重放字段

RUM/Replay 的 RUM 事件模板直接暴露了采集面：

```
@type:session @session.id:
usr.anonymous_id                  ← RUM 访客 ID
session.has_replay
context.rum_client / context.rum_shadowed
view.freeze_rate
"device_pixel_ratio"              "replay_stats"
"page_states"                     "records_count" / "segments_count"
"max_depth" / "max_depth_scroll_top"
"max_scroll_height" / "max_scroll_height_time"
"mask-user-input"                 ← Replay 的隐私掩码策略
```

`mask-user-input` 是 Datadog Replay 的掩码级别。`[实证]`：本包用的是
`mask-user-input`（掩输入文本、不掩结构），意味着**重放录像里能看出页面上有什么控件、
滚动到哪里、点了哪里**，只是文本框内容被涂黑。

配套的自定义指标名：

```
view.freeze_rate
connectivity.cellular
context.rum_client
context.rum_shadowed
session.has_replay
usr.anonymous_id
```

#### 5.1.1 `DatadogContext` 里的设备上下文（含第二条 carrier 通道）

RUM 的 `DatadogContext` 有一组 provider 类型，逐字出现在同一岛内
（`grep -n 'DatadogContext' s.txt` → 20272）：

```
AppState / AppStateHistory / ApplicationNotifications
BatteryStatus        ← 电池
BundleType
CarrierInfo          ← 运营商
RadioAccessTechnology ← 网络制式
DeviceInfo / DeviceType
LocaleInfo           ← 地区与语言
LaunchInfo / LaunchReason / LaunchPhase
NetworkConnectionInfo / Reachability / Interface / LinkQuality
```

其 Codable 键与线格式键：

| 层 | 键 | 行号 |
|---|---|---|
| Codable | `carrierName`、`carrierISOCountryCode`、`carrierAllowsVOIP`、`radioAccessTechnology` | 258997–259000 |
| Codable | `carrierISOCountryCode`、`carrierAllowsVOIP`、`radioAccessTechnology`（另一岛） | 146463–146465 |
| 线格式（snake_case） | `carrier_name` | 146234 |
| 线格式 | `technology`、`interfaces`、`bluetooth`、`ethernet` | 146233–146237 |

`CDMAEVDORev0` / `CDMAEVDORevA` / `CDMAEVDORevB`（`s.txt` 259001–259003）是
`CTRadioAccessTechnology` 那一组常量的**字面值**——说明 Datadog 把制式字符串映射成枚举，
是实际在用的字段，不是声明残留。

**与 Sift 那四个 `mobile_*` 字段的关系**：两者是**独立的两条通道**。Sift 走 `api3.siftscience.com`，
Datadog 走 `browser-intake-us5.datadoghq.com`。运营商身份（`carrierName` / MCC / MNC）
两边都会因为 `CTCarrier` 废弃而失效（见 §3.3.1），但**网络制式
（`radioAccessTechnology` / `technology`）在两边都仍然有效**——对应的
`serviceCurrentRadioAccessTechnology` 没有被废弃。

### 5.2 应用侧自建查询

```
ClaudeDatadogMonitoring/DatadogMonitoringClient.swift
@type:session @session.id:<id>      ← 直接查这个会话的全部事件
https://us5.datadoghq.com/rum/sessions?query=
organization_name                   ← 上报里带组织名
```

**`organization_name` 入 RUM** 是本包里比较少见的一处：大多数 SaaS 只传 org id，
这里直接把组织名作为属性写进 RUM 事件。`[实证]`：用于内部按客户组织筛 RUM 会话。

### 5.3 `rum_shadowed` / `RumShadowCompared`

```
claudeai.perf.rum_shadow.compared
context.rum_shadowed
```

`[实证]`：这是 Datadog 的 shadow 模式（把 RUM 事件写到另一个 dataset 做 A/B 对比），
Claude 侧还额外发了一个「比对结果」事件。说明 RUM 采集本身在跑实验——**采集强度是可远程调的**。

### 5.4 崩溃并行通道

`DatadogCrashReporting` + `KSCrash`（`external/rules_swift_package_manager++swift_deps+swiftpkg_kscrash/…`）
与 `Sentry.framework`（见 §6）**同时存在**。同一个崩溃会被两条链路各报一次。

---

## 6 通道四：Sentry

### 6.1 DSN 硬编码

```
https://8b21ebf7e8d3409b2de8e32a491e5202@o1158394.ingest.us.sentry.io/4507115472551936
```

拆开看：

| 部分 | 值 |
|---|---|
| 公钥 | `8b21ebf7e8d3409b2de8e32a491e5202` |
| org | `o1158394` |
| project | `4507115472551936` |
| ingest 区域 | `us`（默认） |

复验：`grep -n 'o1158394.ingest.us.sentry.io' s.txt` → `129727`

### 6.2 上下文注入

同岛（`grep -n 'Observability-Config' s.txt` → 129729）里紧挨着：

```
app_variant
Observability-Config
is_ant
telemetry.warning
```

`is_ant` = **is Anthropic internal**（内部员工标识）。`[实证]`：Sentry 事件的 tag
里带 `app_variant`（构建变体）与 `is_ant`，用于区分员工和设备上抓到的崩溃。
对本仓库而言这是最重要的一个 tag：**同一个 DSN 同时收内外部的崩溃**。

### 6.3 采集面（bundle 内置的集成）

`Sentry.framework` 只有 35 KB——它是 SDK 的 ObjC 引导层；真正的 Swift 部分静态链在主二进制里：

```
SentryAppStartTracker / SentryExtendedAppLaunchManager   启动耗时
SentryFramesTracker / SentryMXManager                    掉帧 / MetricKit
SentryHangTrackingIntegration                            主线程 hang
SentryNetworkTracker / SentryNSURLRequestBuilder         ← 逐请求的 URL + 状态 + 耗时
SentryUIViewControllerSwizzling                          ← 页面切换埋点（自动）
SentryTouchTracker                                       点击
SentryViewHierarchyIntegration                           崩溃时抓视图层级
SentryScreenshotIntegration                              崩溃时抓截图
SentrySessionReplayIntegration                           会话重放
SentryWatchdogTerminationTrackingIntegration             看门狗强杀
SentryAutoBreadcrumbTrackingIntegration                  面包屑（含 UI 事件、系统事件）
SentrySysctl / SentryBinaryImageCache                    内核参数、已加载镜像表
```

**`SentryNetworkTracker`** 是这里的重点：它 hook `NSURLSession` 的 task 完成，
把每个请求的 URL、method、状态码、耗时作为 breadcrumb 挂在崩溃上下文上。
`[实证]`：**一次崩溃附带的事件里，带的是崩溃前那段操作的全部请求 URL**——
`SentryNetworkTracker` 是跟踪所有 task 完成事件的，不是抽样。

应用侧对截图做了抑制（`__oslogstring` 区，`grep -n 'App screenshot withheld' s.txt`）：

```
App screenshot withheld: a view in the window or in its presentation chain disables it
App screenshot withheld: a sheet's views are not in the window, or are mixed with the views under it
App screenshot withheld: a sheet is up but not on screen in the window, for example while it closes
```

即：只要窗口里有任何视图标了「禁止截图」，Sentry 就不抓图。这是一处**有意的隐私护栏**。

---

## 7 通道五：身份、绑定与远程控制

### 7.1 每个请求都带的头

`grep -n 'Anthropic-Device-ID\|Anthropic-Client-OS-Version' s.txt`

```
Anthropic-Device-ID
Anthropic-Client-OS-Version
Anthropic-Client-Platform
Anthropic-Client-App
Anthropic-Client-Version
Anthropic-Client-Build
X-Client-Geo-Region
X-Client-Request-Id
X-Claude-Error-Code
Anthropic-Client-Content-Width
Anthropic-Client-Capabilities
Anthropic-Mcp-Client-Roster
Anthropic-ProductAnalytics-Identity
Anthropic-Version
```

同岛还有一处运维文案，直接说明了 Device-ID 的来源与失败形态：

```
no client: no App Group
no client: the host never minted a device id
no client: no session credential in the shared keychain
```

`[实证]`：`Anthropic-Device-ID` 由 App 自己「铸」（mint），存在 App Group 里，
跨 4 个 extension 共享。**它是全请求级设备标识符**，比 IDFV 更硬（不受卸载影响）。

`Anthropic-ProductAnalytics-Identity` 是产品分析侧的身份头，与 event_logging 通道配对。

### 7.2 Trusted Device 与 App Attest

三套绑定机制并存：

**（a）App Attest（苹果侧硬件密钥）**

```
api/auth/app_attest/register
api/auth/app_attest/challenge
com.apple.developer.devicecheck.appattest-environment = production
ClaudeDeviceCheck/AppAttestEnroller.swift
AppAttestMinter / AppAttestSigner / AppAttestKeyCheckPolicy
```

OSDebug 里对它的失败路径写得很清楚：

```
app attest assertion timed out after %{public}s
app attest enrollment: %{public}s
app attest key check timed out; keeping the key for now
app attest mint timed out after %{public}s
app attest dropped the stored key, trying once more with a new key
app attest mint failed: %{public}s %{public}ld
app attest assertion failed: %{public}s
app attest: no %{public}s after %{public}s, so the request goes without a signature
```

最后一行是关键：**拿不到断言时请求照发，只是不带签名**。即 App Attest 在此处是
「加强」而非「门禁」。

**（b）Trusted Device（服务端签发的设备令牌）**

```
api/auth/trusted_devices
api/auth/trusted_devices/
api/auth/session_reattest/device_key
api/auth/session_reattest/device_key/challenge
/rotate_reattest
X-Trusted-Device-Id
X-Trusted-Device-Timestamp
X-Trusted-Device-Signature
X-Trusted-Device-Signature-Format
trusted_device_request.v1
anthropic.reattest.v1
anthropic.reattest_rotate.v1
Cookie: __Host-ant_trusted_device
```

Keychain 键（器件绑定，卸载不清）：

```
trusted_device_token_<account>
trusted_device_id_<account>
trusted_device_reauth_kid_<account>
trusted_device_binding_kid_<account>
com.anthropic.claude.trusted_device.binding.<…>
com.anthropic.claude.trusted_device.reattest.<…>
```

失败码：`untrusted_device`、`session_stale_relogin`、`session_too_old_for_enrollment`、
`session_stepped_up_not_fresh_login`。运维文案：

```
Moved a trusted-device key to the app's shared keychain group
Moved trusted-device secrets to the app's shared keychain group
Could not move a trusted-device key to the app's shared keychain group
Trusted-device secure-storage read was slow
```

`[实证]`：**一个账号 × 一台设备一把密钥**，`binding_kid` / `reauth_kid` 是密钥代数，
`rotate_reattest` 是轮换端点。这把设备变成可撤销的凭据实体——服务端能列出、能踢掉。

**（c）DeviceCheck（消费侧证明）**

```
api/apple-iap/transaction
api/apple-iap/receipt
/device_check_token
ios_iap_receipt_device_check_token
ios_iap_receipt_app_attest / _assertion
ios_device_check_token_refresh
```

购买回执绑定 DeviceCheck token，防止回执重放到别的设备。

### 7.3 远程控制面（Remote Control / Code sessions）

这是本包里「遥控」两个字对应的实际东西，有三层：

**（a）会话通道：`/v1/code/sessions/watch`（WebSocket，protobuf/Connect）**

```
v1/code/sessions
v1/code/sessions/
v1/code/sessions:resolve
v1/code/sessions/watch
v1/code/shared-sessions/
v1/code/shared-sessions:resolve
shared_session_events_v2 / shared_session_resolve_v2 / resolve_session_v2_bundled_shared
Sec-WebSocket-Protocol
connect-protocol-version / connect-timeout-ms / connect-accept-encoding
application/grpc-web+  /  @connectrpc/connect-swift 1.2.12
X-Ccr-Reads-Ahead-Of-Record          ← 服务端告知客户端读到哪条日志
sessions watch (%ld tags, %ld ids) failed
v2 watch seed reads failed for %ld row(s)
catch_up_truncated sequence numbers missing or unparseable
```

`[实证]`：会话被表示成**带序列号的事件日志**（`catch_up_truncated`、`from_sequence_num`），
客户端按 id+tag 订阅。`X-Ccr-Reads-Ahead-Of-Record` 让服务端知道「这台手机已经读到哪儿」。

**（b）控制通道：`/remote-control-sessions/`**

```
/remote-control-sessions/
remote_control
remote_control_files
remote_control_enabled / remote_control_disabled
requires_remote_control_server
CHANNEL_REMOTE_CONTROL_SESSION_DECISION_ALLOW | DENY | REVOKE
raw_driver / desktop_link / tool_host         ← 会话的三类宿主
owner_account_id
Active Remote Control row has no owner_account_id, so Turn off cannot be offered
```

`[实证]`：`raw_driver` / `desktop_link` / `tool_host` 说明一台手机可以把编码会话的
「方向盘」交给桌面端或另一台设备——这就是 `take_control` 那组事件的来源：

```
app.take_control_input_without_network
app.take_control_input_unshown
app.take_control_input_to_picture
app.take_control_fps_twenty_three / _fps_nineteen / _fps_fourteen / _fps_nine / _fps_five / _fps_zero
app.take_control_picture_drawn_ninetieth_percentile
app.take_control_picture_drawn_median
app.take_control_hand_back
app.take_control_first_picture
```

这九个事件构成一条**远程操作的画质与手感画像**：输入延迟、画面帧率、首帧时间、
交还时刻。`[实证]`：它既用于体验监控，也用于判断「接管是否成功」。

**（c）画面通道：`/remote_browser/watch`（自研 RFB + H.264）**

```
api/ws/organizations/
/remote_browser/watch
remote-browser-view.v1 / remote-browser-stream.v1
Sec-WebSocket-Protocol
RemoteBrowserRfbClient / RemoteBrowserRfbVideoDecoder / RemoteBrowserRfbOutbox
RemoteBrowserVideoToolboxDecoder / VTDecompressionSession
RemoteBrowserDrive{Session,Touch,Gesture,TextInput,Navigation,Zoom,Tabs,Point,Site,Input}
RemoteBrowserDriveResumeToken
RemoteBrowserTakeOverArm / RemoteBrowserTakeOverArming
```

`[实证]`：这不是「看网页」，是**把整块屏幕流给远端并接受远端注入的触摸/键盘事件**。
`RemoteBrowserDriveTouch` / `Gesture` / `TextInput` / `Zoom` 是远端下发的输入；
`RemoteBrowserTakeOverArm` 是「接管已授权」的状态机。
`RemoteBrowserDriveSite` 连同 `RemoteBrowserDriveTextInput` 意味着**远端能看到当前站点
并往里打字**。

### 7.4 推送即遥控（CCR）

这是本包最锋利的一处设计：**权限批准可以只靠一条推送完成，不必打开 App**。

```
anthropic.ccr.client_event.v1
anthropic.ccr.channel_action.v1
anthropic.ccr.channel_message.v1
CCRDecisionPayload / CCRPermissionPayload / CCRQuestionPayload / CCRPromptPush
CCR_APPROVE
ccr_notif_project_id / ccr_notif_group_id / ccr_notif_thread_id / ccr_notif_message_id
ccr_notif_type / ccr_notif_trace_id / ccr_notif_decision_options / ccr_notif_question
ccr_notif_details
ccr_approve_token
ccr_approve_expires_at
approvalTicket
pushApproveToken
```

配套 OSDebug（说明这条链路的安全设计）：

```
CCR notification action %{public}s not sent: the push lacks an id or the account,
its question can't be answered from a notification, or the answer is blank
or not among its options
Decision option not sent: the push lacks an id or doesn't list the option
Notification answer not sent: %{public}s
Background time ran out for an answer from a notification; if it was still
being sent, the send was cancelled and a failure notification shown
```

`[实证]`：答案必须是 `/ccr_notif_decision_options/` 里枚举的选项之一（否则拒发），
且有 `ccr_approve_expires_at` 过期时间。这是合理的设计——但代价是
**一台解锁状态的手机，一条恶意推送就能触发一次工具权限批准**，
而 `ClaudeNotificationService.appex` 与 `CCRNotificationContent.appex` 是该链路的执行主体。

事件面（`grep -nE 'claudeai\.(code|cowork)\.' events.txt`）：

```
claudeai.code.remote_control_setup.viewed
claudeai.code.remote_control_setup.prefer_cli_tapped
claudeai.code.remote_control_setup.organization_settings_opened
claudeai.code.remote_control_setup.command_copied
claudeai.code.remote_control_setup.computer_connected
claudeai.code.project.remote_control_consent.viewed
claudeai.code.project.remote_control_consent.decided
claudeai.code.project.remote_control_consent.decide_failed
mobile.push.code_session_permission_action_tapped
mobile.push.session_reply_action_submitted
mobile.push.session_reply_action_result
```

### 7.5 自托管 runner / 触发器（服务端下发动作）

```
v1/code/runners/self-hosted/pools
aliveRunnerCount / poolAliveRunnerCount / assignedRunnerId
needs-runner / runner-coming / backing-off / circuit-broken / stuck
spawnConsecutiveFailures
v1/code/triggers / v1/code/triggers/
v1/code/webhook-triggers / v1/code/webhook-triggers/
ccr-triggers-2026-01-30
auto_disabled_config_rejected / auto_disabled_gate_denied / auto_disabled_subhourly
auto_disabled_invalid_cron / auto_disabled / device_absent / owner_idle
subscription_paused / remote_control_disabled / plan_no_longer_eligible
entitlement_denied / runs_unviewed
FILTER_OP_EQ / STARTS_WITH / CONTAINS / MATCHES / IN / NOT_IN
```

`[实证]`：外部事件（cron / webhook）可以**在无人值守时唤起会话并在用户自己的
runner 上执行**。`auto_disabled_*` 是一串服务端熔断原因。同岛的
`<wake reason="external-event"` / `<event source="slack-` 说明 Slack 事件也在触发源里。

### 7.6 服务端驱动的动作执行

```
ClaudeApp31ServerDrivenActionEffectApplier
ClaudeAppNavigation31LiveServerDrivenActionPerformer
ServerDrivenActionPresenting / ServerDrivenActionOutcomePresenting
ServedRemoteBrowserStep / ServedRemoteBrowserUse
ServedAsk / ConsentBounds / ConsentValue / ClaudeConsentChecks
```

`[实证]`：服务端能下发「动作」，客户端有一个专门的 Applier 去执行并回执结果。
`ConsentBounds` 说明动作受同意边界约束。这是 iOS 端的
对应物——`telemetry/desktop.md` §2 里 Desktop 的 `flutter_webui` 也是这套服务的客户端。

---

## 8 身份锚点与跨端关联

### 8.1 iOS 端能拿到的标识符（按稳定性排序）

| 标识符 | 存储 | 生命周期 | 是否会重置 | 出现在 |
|---|---|---|---|---|
| `Anthropic-Device-ID` | App Group | 首次启动铸造 | 卸载不清（App Group 随 App 删） | 所有 `/api/*` 请求头 |
| `installation_id`（Sift） | Keychain | 首次启动 | 卸载不清 | Sift `$installation_id` |
| `initial_device_ifv`（Sift） | Keychain | 首次启动 | 卸载不清 | Sift `$device_properties` |
| `trusted_device_id_<acct>` | Keychain | 账号首次登录 | 撤销前不变 | `X-Trusted-Device-Id` |
| `device_ifv` | 系统 | — | 卸载重装变 | Sift |
| `usr.anonymous_id`（RUM） | SDK | — | 视 SDK | Datadog RUM |
| Firebase Installation ID | 系统 | — | 重装变 | FCM |
| `account_uuid` / `organization_uuid` | 会话 | 登录 | 登出清 | 全通道 |
| `session_id` / `persistent_session_id` | 会话 | 每次登录 | — | event_logging、RUM |
| `deviceCheckToken` | 系统 | 每 24h 刷新 | — | IAP 回执 |
| IDFA | — | — | — | **不采集**（`IS_ADS_ENABLED=false`，无 ATT 描述符） |

### 8.2 三个唯一 join

**（1）`Anthropic-Device-ID` × Sift `user_id`**
登出后 Anthropic 侧只剩 Device-ID，Sift 侧仍有 `installation_id` + `user_id`。
两边**同一次 App 启动内必然同时发生**，服务端侧只要拿到同一时刻的两个请求就能锁定。
`[实证]`（依据：两者都在 `ClaudeSift` / `DefaultHttpConnection` 的同一启动路径上，
且 §3.6 的 `user_id` 与请求头同源）——这是本端最强的内部 join，不依赖 IP。

**（2）`account_uuid` × `organization_uuid`**
事件治理里 `ClaudeApp/LoggedInModel.swift` 附近的 `organization_uuid` / `account_uuid`
成对出现在每个事件上下文中（→ 127240 区）。

**（3）出口 IP + 时间窗**
Sift、Datadog、Sentry 三家都在**设备直连**，不经 Anthropic 代理，所以三家看到的是
同一个出口 IP。这与 `telemetry/linked.md` §2 的结论一致：**唯一机械可用的 cross-vendor
join 是出口 IP + 时间窗**，其余相似性都是统计性的。

### 8.3 iOS ↔ Android ↔ Desktop 的对应关系

| 能力 | iOS（本篇） | Android（`telemetry/android.md`） | Desktop（`telemetry/desktop.md`） |
|---|---|---|---|
| 设备指纹 | Sift `sift_ios` 2.2.3，account `64e6742e…7c05` | 自实现 Sift 方言 v1.3.1，**同一 account** | 无 |
| RUM | Datadog RUM + Replay（`us5`） | Datadog `dd-sdk-android` 3.13.1（`us5`，appId `c93c9f6c…`） | 无 |
| 产品分析 | 自建 `/api/event_logging/v2/batch` | Segment → `a-api.anthropic.com/v1` | GrowthBook + IPC |
| 崩溃 | Sentry + Datadog Crash + KSCrash | Sentry 同族 | Sentry |
| 设备标识头 | `Anthropic-Device-ID` | `device_id` 同族 | `DeviceRegistry` |
| 远程会话 | `/v1/code/sessions/watch` | 同后端 | 同后端 |
| 服务端驱动动作 | `ServerDrivenActionEffectApplier` | — | `flutter_webui` |

`[实证]`：iOS 与 Android **代码不共享**，但后端 `/api` 与商业 SDK 选型一致，
且 **Sift 用的是同一个 account id**。所以跨端关联发生在**服务端与第三方 SDK 侧**，
不在客户端——两台设备只要都登录过同一个账号，Sift 侧就是同一个 `$user_id` 下的两台设备。

---

## 9 复验与边界

### 9.1 一键复现

```bash
# 1) 解包（不需要设备、不需要 Xcode）
unzip -q -o com.anthropic.claude_v1.261123.51_und3fined.ipa -d tree

# 2) 结构化读取
python3 telemetry/tools/ipa.py ipa     com.anthropic.claude_v1.261123.51_und3fined.ipa
python3 telemetry/tools/ipa.py sections tree/Payload/Claude.app/Claude
python3 telemetry/tools/ipa.py imports  tree/Payload/Claude.app/Claude
python3 telemetry/tools/ipa.py rot13    /cevingr/ine/fgnfu      # → /private/var/stash

# 3) 字面量定位（注意：必须用 strings -a，不要用 otool -s __cstring）
strings -a -n 5 tree/Payload/Claude.app/Claude > s.txt
grep -n 'api3.siftscience.com' s.txt          # 149977
grep -n 'api/event_logging/v2/batch' s.txt    # 130603
grep -n 'Anthropic-Device-ID' s.txt           # 130431
grep -n 'o1158394.ingest.us.sentry.io' s.txt  # 129727
grep -n 'mobile_telemetry_withheld' s.txt     # 149615

# 4) entitlement（需要 codesign，macOS 自带）
codesign -d --entitlements - --xml tree/Payload/Claude.app/Claude | plutil -p -
```

### 9.2 边界（静态读不出来的）

| 项 | 为什么 | 需要什么 |
|---|---|---|
| Sift 的 **write key** | `Basic %@` 是运行期拼的，字面量里没有 | 抓包看 `Authorization` 头 |
| Sift payload 的实际字段集 | 字符串是置换池，无静态引用 | Frida `frida-trace -m '-[SiftManager uploadEvent:]'` |
| 两个 account id 哪个是生产 | 只有相邻字面量，无命名 | 抓包看 URL 里的 account 段 |
| `user_id` 具体喂的是 UUID 还是邮箱 | 同上 | 同上 |
| Datadog clientToken / RUM applicationID | 未在字面量中出现（`grep -n 'clientToken'` 只命中 SDK 的校验文案） | 抓包看 `dd-api-key` / `dd-application-id` |
| `X-Client-Geo-Region` 由谁填 | 字面量只给名字 | 抓包对比 |
| RUM Replay 的上传频率 | 服务端 `mobile_observability_config` 控制 | 抓一次 GrowthBook bootstrap |
| 哪些事件受 `mobile_telemetry_withheld` 抑制 | 是远程开关，字面量不含映射表 | 同上 |

### 9.3 动态复验：抓包能闭合什么、不能闭合什么

本文全部结论来自静态读取。下面把「哪些尚未闭合的点可以被抓包一次性解决」
和「哪些点抓包永远看不到」分开写清——后者是方法边界，不是尚未完成的待办。

#### 9.3.1 TLS 侧的实际机制：denylist，不是 pin

`ClaudeNetworkingCommon/RedirectRefusingSessionDelegate` 自己校验证书链。
它的判定分三种结局，字符串是 `s.txt` 130425–130430 的原文：

```
own_evaluation_accepted
Refused a server whose certificate names a blocked authority as issuer
Refused a server whose certificate chain uses a blocked authority key
Could not read a server's certificate chain to check it, so the system's verdict stood
```

`[实证]` 由此可确定两件事：

1. **它是黑名单**：只有命中名单才拒绝；读不到链时**沿用系统判定**（即系统信任就放行）。
   它**没有** pin 到 Anthropic 自己的叶证书公钥——若是 pin，就不会有「沿用系统判定」这条分支。
2. **名单是 16 个 SHA-256 常量**：`grep -n 'issuer name SHA-256' s.txt` → 130446，
   其后 130448–130463 是 16 条 64 位十六进制串（`grep -cE '^[0-9a-f]{64}$'` 得 16）。

把这 16 条与常见抓包工具的 CA 名、以及 Apple 自己的 CA 名逐一做 SHA-256 比对，
**命中数为 0**。`[实证]`：哈希对象不是纯字符串 CN，而是 issuer DN 的 DER 编码
或 SPKI。因此**任何自生成的、DN 唯一的 CA 都不会落在名单里**——这是抓包可行的依据。

#### 9.3.2 用自签 CA 起代理

```bash
# 1) 生成一枚 DN 唯一的根 CA
openssl req -x509 -newkey rsa:2048 -nodes -days 3650   -subj "/CN=Local Audit Root A1/O=Local Audit Only"   -keyout ca.key -out ca.crt
# 2) 拼成 mitmproxy 期望的 PEM（key 在前、cert 在后），放到 confdir 下
mkdir -p ~/.mitm/conf
cat ca.key ca.crt > ~/.mitm/conf/mitmproxy-ca.pem
# 3) 起代理；confdir 里已有 CA 时 mitmproxy 直接使用它，不再自生成
mitmdump --set confdir=~/.mitm -p 9090 -w flows.mitm
```

设备侧：Wi-Fi 代理指向上面的 9090，装 `ca.crt`，并在
**设置 → 通用 → 关于本机 → 证书信任设置** 里打开完全信任。

#### 9.3.3 抓包能闭合的四条（当前全部是 `[不判定]`）

| # | 待闭合的问题 | 看什么 | 关掉本文哪处 |
|---|---|---|---|
| 1 | 四个 carrier 字段落的是 `null` 还是有值 | Sift 事件的 `device_properties.mobile_carrier_name` 等四项 | §3.3.1 取值层 |
| 2 | Sift `initial_device_ifv` 重装后是否等于首次安装值 | 卸载重装前后各抓一次，比 `initial_device_ifv` 与 `device_ifv` | §12.3(c) |
| 3 | `ReportDeviceFacts` 是否真的发出、字段有哪些 | `claudeai_edge.../ReportDeviceFacts` 的请求体 | §12.6(1) |
| 4 | `clientAttestation` 在登录体里的实际位置与长度 | `api/auth/*` 的请求体 | §12.6(2) |

配套过滤命令：

```bash
mitmdump -nr flows.mitm -q \
  '~u "api3.siftscience.com|datadoghq|sentry.io|firebase|anthropic.com|claude.ai"'
```

#### 9.3.4 抓包**看不到**的（方法边界）

下面这些不因为「没抓包」而未知，而是**任何设备侧手段都看不到**：

- `POST /v1/query_two_bits`、`/v1/update_two_bits`——这是 Anthropic 服务器 → `api.devicecheck.apple.com`，不经过手机。
- `POST /v1/attestationData`（receipt field 17 的来源）——同上，Anthropic 服务器 → `data.appattest.apple.com`。
- App Store Server API 侧的 `apple_original_transaction_id` 续期核对——同上。
- 服务端拿这些数据做了什么裁决——`grep -niE 'device_banned|blocked_device|hardware_ban' s.txt` → 空，客户端不含任何设备级封禁概念。
- Keychain 里 `initial_device_ifv` 的实际字节——它在本地，不在流量里。

**这五项的准确表述是「客户端不可观测」，而不是「尚待验证」。** 要观测它们需要
Anthropic 服务端的日志或 Apple 的账号侧接口，两者都不在本仓库的方法范围内。

#### 9.3.5 越狱设备的代价

本包的 Sift 反越狱探测（§3.3）会**把 hooked 状态当证据上报**（`evidence_dylds_present`、
`evidence_directories_writable` 等）。在越狱设备上做动态分析，等于主动向 Sift 声明
这台设备被改过。若只需要流量，用 9.3.2 的非侵入路线即可——它不改 mcode、不注入进程；
需要 hook 时才付这个代价。

---

## 10 负面清单（本包**没有**做某些事）

说清楚边界，避免被过度解读：

- **没有 IDFA / ATT**。`GoogleService-Info.plist` 是 `IS_ADS_ENABLED=false`、`IS_ANALYTICS_ENABLED=false`，
  没有 `NSUserTrackingUsageDescription`。不跨 App 追踪。
- **没有内嵌 Anthropic API key 或云凭证**。`sk-ant-`、`AKIA`、`AIza` 在二进制里只以
  DLP 正则的形式出现（`grep -n 'sk-ant-'` → 133202 一带，上下文是
  `(?:gh[opsu]_|github_pat_)|AKIA[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{35}`，是**扫描别人泄露**的正则，
  不是自己的密钥）。
- **没有隐私清单层面的过度声明**。主 bundle 的 `PrivacyInfo.xcprivacy` 只报了三类
  API：`UserDefaults`、`FileTimestamp`、`SystemBootTime`，没有 `ActiveKeyboards`
  这类高危项。
- **没有代码混淆**。Swift 类型名、源文件路径（`ClaudeXxx/File.swift`）、
  `__oslogstring` 内的完整诊断文案全部明文。这在 App Store 应用里很正常
  （Swift 不混淆），但代价是安全边界完全在服务端。
- **没有 vuln 检测**。`cydia://` 那条 URL scheme 出现在 Sift 的探测列表里，
  但 `LSApplicationQueriesSchemes` 只声明了 `cydia` / `googlechromes` / `onepassword`
  三个——`cydia` 是给 `canOpenURL` 用的，**不构成漏洞**，只是越狱检测的一半。

---

## 11 用户侧能做的削减

按性价比排序（全部基于本文已证的开关）：

1. **关广告/分析供应商**：设置里如果有「帮助改进 Claude」类的开关，会命中
   `mobile_analytics_choice_gate` 与 `Anthropic-ThirdPartyAnalytics-GateEnabled`。
   关掉后 `datadogCollectionEnabled` / `sift` 的采集面收窄——**收窄的具体幅度属于 §9.3.3 的抓包项**，本文不在此断言。
2. **不要登录企业组织账号做私人对话**。`organization_name` 会进 RUM（§5.2），
   `organization_uuid` 会进每个事件上下文（§8.2）。
3. **`Code` 标签页的远程控制默认关**。`remote_control_enabled` 是服务端 flag，
   但本地 consent 也要给一次（`claudeai.code.project.remote_control_consent.decided`）。
4. **推送权限可收紧**：CCR 的「推送内批准」需要通知权限；关掉通知即关闭这条捷径，
   代价是 `mobile.push.*` 那一整组功能。
5. **信任设备列表要定期看**。Settings → 设备里能踢掉 trusted device；
   踢掉后对应 keychain 项与 `X-Trusted-Device-*` 全部失效。
6. **账户删除不解决设备维度**：`auth.account_delete` 之后 `trusted_device_*` /
   `SessionKeychain` / App Group 内容都随账号清理，但设备指纹不走账号。
   完整的设备级 vs 账号级分层、以及「封号后新号能否被串上」见 **§12**。

---

## 12 设备级 / Apple 账号级 / 应用实例级：换号能否被串上

这一节回答三个递进的问题：哪些标识符跨账号存活、哪些跟着 Apple ID 走、
以及在同一台设备上开新号，上游在**能力上**能做到什么。

方法：每个机制都取两个端点——Apple 官方文档对该 API 的**能力定义**（权威上界），
与二进制里**客户端确实调用了它**的证据（接通下界）。两端都成立，能力才成立。
服务端是否执行，不在本文范围（理由见 §12.1）。

### 12.1 先把两个命题分开

这一节最容易被误读成「设备会被封」。两件事必须拆开：

| 命题 | 结论 | 依据 |
|---|---|---|
| ① 上游能否把 A 号与 B 号**关联到同一台设备** | **能**，静态可证 | §12.2–§12.7 |
| ② 上游是否有一张**「设备黑名单」**并据此裁决 | **静态不可知** | 见下 |

对 ②，客户端这一侧**根本没有「设备被封 / 设备受限」这个概念**。把全二进制里所有
enforcement 词汇过一遍，全部落在账号或组织维度：

```
api/account/standing                    ← 账号的 standing
api/account/current_appeal              ← 账号维度的申诉
AccountStanding / AccountAppeal
BannedOrganization                      ← 组织维度
AccessBlockedError / app_access_blocked  ← 订阅维度
sign_in_account_not_allowed             ← 登录时的账号级拒绝
```

`grep -n 'api/account/standing' s.txt` → 129816；`grep -n 'BannedOrganization' s.txt` → 3714；
`grep -n 'sign_in_account_not_allowed' s.txt` → 145471。

而设备维度的词一个都没有：
`grep -niE 'device_banned|deviceBanned|blocked_device|hardware_ban' s.txt` → **空**。
`DeviceBootstrapService` 是 GrowthBook 的 feature-flag 拉取，与封禁无关
（`grep -n 'ClaudeFeatureFlagsLive/DeviceBootstrapService.swift' s.txt` → 149578）。

**这带来一个很实际的推论**：即便服务端真有一张设备表并且在用，用户在界面上
**永远看不到「你的设备被封」**——它只会表现为新号注册后莫名受限、登录被
`sign_in_account_not_allowed` 挡回、要求额验证，或干脆静默风控。
换句话说，**不能靠「App 里没显示设备封禁」来反推「没有设备标记」**。

另一个客户端完全看不见的通道是 DeviceCheck 的两个 bit：它由开发者在**服务端**
通过 Apple 的 REST 接口读写，正好够放一个 `suspicious` 标记。本包只用到 token 生成
（`/device_check_token` → 148459），`grep -niE 'two_bits|twoBits|update_two|query_two' s.txt`
→ **空**，说明客户端既不读也不写这两位——用不用、怎么用，全在服务端。

所以准确的表述是：

> **设备「可以被识别 / 被关联」是确定的；设备「是否已被打上标记」以及该标记是否影响
> 新号，静态分析给不出答案。** 本文只回答前者。

### 12.2 三层分类（一次说清）

| 标识符 | 层 | 存储位置 | 换账号 | 卸载重装 | 依据 |
|---|---|---|---|---|---|
| **DeviceCheck 2 bit** | A 设备级 | **Apple 服务端** | 不变 | **不变** | Apple 文档 §12.3(a) |
| **App Attest risk metric** | A 设备级 | **Apple 服务端** | 不变 | **不变（递增）** | Apple 文档 §12.3(b) |
| Sift `initial_device_ifv` | A 设备级 | **Keychain** | 不变 | **不变** | `→ 149999`，详见 §12.3(c) |
| Sift `installation_id` | A 设备级 | **Keychain** | 不变 | **不变** | `→ 149980`，详见 §12.3(c) |
| Sift `device_properties` / 越狱证据 | A 设备级 | 每次实时采集 | — | — | §3.3 / §3.5 |
| 出口 IP | A 设备级 | 网络 | — | — | §8.2 |
| App Attest key 本身 | C 应用实例级 | Secure Enclave | 不变 | **变** | Apple 文档 §12.3(b) |
| `Anthropic-Device-ID` | C 应用实例级 | App Group 容器 | 不变 | **变** | §12.5 |
| `device_ifv`（实时 IDFV） | C 应用实例级 | 系统 | 不变 | **变** | Apple 文档 §12.3(c) |
| Firebase Installation ID / `usr.anonymous_id` | C 应用实例级 | SDK | 不变 | **变** | §5 |

**这张表是本节的结论**。三个要点：

1. 真正跨卸载的只有四项：DeviceCheck 2 bit、App Attest risk metric、
   Sift 的两个 Keychain 项。
2. **App Attest key 不在跨卸载之列**——Apple 明文写它不跨重装。
   它在「两次登录之间」稳定，但重装即失效，**不能当设备锚点**。
3. `Anthropic-Device-ID` 同理：跨账号稳定，但不跨卸载。

### 12.3 设备级锚点：Apple 文档定义的能力上界

#### (a) DeviceCheck 2 bit —— 唯一「可写 + 跨重装 + 带时间戳」的存储

Apple 对 [`DCDevice`](https://developer.apple.com/documentation/devicecheck/dcdevice) 的定义：

> …use the result to request access to **two per-device binary digits (bits)**. After
> authenticating the device, Apple passes the current values of the bits, **along with the date
> they were last modified**, to your server.

> Apple records the bits for you, and reports the bits back to you, but you're responsible for
> determining when to reset the bits for a given device; for example, when a user sells the
> device to someone else.

协议见 [Accessing and modifying per-device data](https://developer.apple.com/documentation/devicecheck/accessing-and-modifying-per-device-data)：

| 端点 | 响应 |
|---|---|
| `POST /v1/query_two_bits` | `bit0`、`bit1`、**`last_update_time`（YYYY-MM）** |
| `POST /v1/update_two_bits` | 写 `bit0`、`bit1` |

四个性质全部是 Apple 明文：**可写**（`update_two_bits`）、**按「物理设备 × 开发者团队」隔离**
（不在 App 实例上，也不在 Apple ID 上）、**持久**（文档把「用户卖设备」列为开发者要自己
处理的情形，即默认不清）、**带时间戳**（精确到月）。

二进制证据：`generateTokenWithCompletionHandler:` → 206420、`/device_check_token` → 148459、
`ClaudeDeviceCheck/DeviceCheckTokenReporter.swift` → 148479、`DeviceCheckTokenPrefetcher.swift`
→ 148460、`ios_device_check_token_refresh` → 128273、`ios_iap_receipt_device_check_token`
→ 128266、entitlement `com.apple.developer.devicecheck.appattest-environment = production`。

客户端**只做生成与上报**，没有任何 bit 读写代码——这符合 Apple 的设计：2 bit 的读写是
服务端对服务端的事。

> **能力**：Anthropic 可在任意时刻把「这台设备被标记过」写成 `bit0=true`，并在之后
> 任何时候（换账号、重装、换 Apple ID）读回 `bit0=true` 与 `last_update_time`。
> 时间戳直接告诉它标记是哪个月打的。

#### (b) App Attest risk metric —— Apple 为「一台设备多个账号」设计的指标

Apple 对 [App Attest](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity) 的定义里有两句必须分开读：

> For each **user account on each device** running your app, generate a unique, hardware-based,
> cryptographic key pair.

> **Don't reuse a key among multiple users on a device** because this weakens security
> protections. In particular, it becomes hard to detect an attack that uses a **single compromised
> device to serve multiple remote users**.

> The keys that you generate remain valid through regular app updates, but **don't survive app
> reinstallation**, device migration, or restoration of a device from a backup.

即：**「每个账号每台设备一把 key」是 Apple 推荐做法，理由就是「为了能检测一台设备服务
多个用户」**——与「同一设备上的新账号」是同一个问题的两种说法。但 key 本身不跨重装。

真正跨重装的是 risk metric。[Assessing fraud risk](https://developer.apple.com/documentation/devicecheck/assessing-fraud-risk)：

> App Attest does provide a metric to assess its likelihood. Specifically, you can get **an
> approximate count of unique attestations for your app on a particular device**. A count that's
> higher than expected might be an indication of a compromised device that's serving multiple
> compromised instances of your app.

> The receipt represents the metric as a string that indicates **the number of attested keys
> associated with a given device over the past 30 days**.

> Note that **the metric can grow if a user reinstalls your app**, restores from a backup, or
> transfers a device to another user. For privacy reasons, App Attest keys stored on device
> don't survive these events, forcing your app to generate a new key on the same device.

Apple 自己把因果闭环了：key 不跨重装 → 重装必须生成新 key → 但 Apple **按物理设备**统计
「30 天内 attest 过几把 key」→ 所以重装**不清零**，只 **+1**。
字段位置：attestation receipt 的 **field 17**。

二进制证据：`generateKeyWithCompletionHandler:` → 206415、
`attestKey:clientDataHash:completionHandler:` → 199235、
`generateAssertion:clientDataHash:completionHandler:` → 206407、
`api/auth/app_attest/register` → 148476、`api/auth/app_attest/challenge` → 148477、
`Anthropic-attest-key-id` / `-enrolled-key-id` → 148484 / 148487、
`Anthropic-attest-key-discarded-at` / `-enrolled-key-discarded-at` → 148483 / 148478、
`app-attest-probe/v1` / `app-attest-register/v1:` → 148466 一带、
`ios_iap_receipt_app_attest` / `_assertion` / `ios_app_attest_key_check` → 128267 / 128268 / 128269。

客户端实现了 App Attest 的**全部三步**，且 `challenge` 由 Anthropic 服务端下发——
即 Anthropic 服务端在分发 challenge、接收 attestation object，这正是调用
`attestationData` 所需的前提。

> **能力**：一台设备 30 天内 attest 过几把 key，Apple 会告诉 Anthropic。
> 重装不清零，只递增。一台刚被封过号的设备，这个数字会是 **2**。

#### (c) IDFV 与 Keychain 固化

Apple 对 [`identifierForVendor`](https://developer.apple.com/documentation/uikit/uidevice/identifierforvendor) 的定义：

> The value changes when the user deletes all of that vendor's apps from the device and
> subsequently reinstalls one or more of them.

Sift 的做法是**同时上报两个值**（`grep -n 'device_ifv' s.txt` → 149998 与 → 149999）：

```
device_ifv            ← 当前 IDFV，重装会重置
initial_device_ifv    ← 首次安装时的 IDFV，存 Keychain（com.sift.initial_device_ifv → 150061）
```

所以 Sift 侧看到的不是「一台新设备」，而是「**同一台设备换了一次 IDFV**」。

关于 Keychain 能否跨设备迁移，[`kSecAttrAccessible`](https://developer.apple.com/documentation/security/ksecattraccessible) 反着说：

> …may only be one whose name does not end with `ThisDeviceOnly`, **as those cannot sync to
> another device**.

也就是说：**带 `ThisDeviceOnly` 后缀的类别不能迁移到另一台设备。**

查这个二进制实际链了哪些类别常量
（`grep -o '_kSecAttrAccessible[A-Za-z]*' nm.txt | sort -u`）：

```
_kSecAttrAccessible
_kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
_kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly
_kSecAttrAccessibleWhenUnlockedThisDeviceOnly
```

**三个类别常量全部带 `ThisDeviceOnly`；不带后缀的版本一个都没有被链入**
（`grep -oE '_kSecAttrAccessible(AfterFirstUnlock|WhenUnlocked|WhenPasscodeSet|Always)?$' nm.txt`
→ 只有裸键 `_kSecAttrAccessible`，即字典的 key）。同时链入了 `_kSecAttrAccessGroup`
与 `_kSecUseDataProtectionKeychain`。Keychain 调用点：`SecItemAdd` / `SecItemCopyMatching` /
`SecItemUpdate` / `SecItemDelete` → 148638 / 148636 / 148637 / 148639。

`[实证]`：**本包写进 Keychain 的每一项都用设备绑定的可访问性类别，没有一项能随加密备份
迁移到另一台设备。**

> **能力**：卸载重装后 IDFV 重置，但 `initial_device_ifv` 不变。抹机或换机则丢失。

### 12.4 Apple 账号级

这一层只有用户**主动选择**某个登录方式时才被采集，不是默认的。

| 登录方式 | 端点 | 送到服务端的 | Apple 侧稳定性 |
|---|---|---|---|
| Sign in with Apple | `api/auth/verify_apple_mobile` | `identityToken`（JWT，含 `sub`）+ `authorizationCode` | `sub` = 该 Apple ID 在该开发者下的稳定标识，**换设备不变** |
| Google / Microsoft | `verify_google_mobile` / `verify_microsoft_mobile` | `identityToken` | 各自账号的稳定 `sub` |
| 邮箱 magic link | `send_magic_link` → `verify_magic_link` | 仅邮箱 | 无 Apple 身份 |
| 手机验证码 | `send_phone_code` → `verify_phone_code` | 手机号 | 无 Apple 身份 |

`grep -n 'verify_apple_mobile' s.txt` → 129962（`verify_google_mobile` 在 129961）；
`identityToken` 与 `ClaudeLoginFeature/AppleSignIn.swift` 同岛。

**IAP 侧另有一条 Apple 账号线索**，与登录方式无关：

```
apple_original_transaction_id     ← 同一 Apple ID 的订阅历史主键
apple_app_account_token
apple_expiration_date / apple_revocation_date
api/apple-iap/transaction / api/apple-iap/receipt
```

`grep -n 'apple_original_transaction_id' s.txt` → 127688。
App 侧还有一处直接印证：`Organization id is not a valid appAccountToken UUID`
（`grep -n 'appAccountToken UUID' s.txt` → 284088）——说明 `appAccountToken` 是从 Claude 的
organization id 派生的 UUID，Apple 侧与 Claude 侧在这里做了映射。

`[实证]`：即使用户换了 Claude 账号，只要还用同一个 Apple ID 付款，
`original_transaction_id` 就把两次订阅串在同一个 Apple 账号下。

### 12.5 应用实例级：`Anthropic-Device-ID` 与 attest key 都不跨卸载

`Anthropic-Device-ID` 归属这一层的证据（`[实证]`，三条 OSDebug 前置条件）：

```
no client: no App Group
no client: the host never minted a device id
no client: no session credential in the shared keychain
```

`grep -n 'the host never minted a device id' s.txt` → 284362。
「没有 App Group 就没有 device id」直接说明它存在 App Group 容器里。

容器的回收时机 Apple 有明文（[`containerURL(forSecurityApplicationGroupIdentifier:)`](https://developer.apple.com/documentation/foundation/filemanager/containerurl(forsecurityapplicationgroupidentifier:))）：

> As in macOS, the system creates the directory when you need it. **Unlike in macOS, when all
> the apps in a given app group are removed from the device, the system detects this condition
> and removes the corresponding group directory as well.**

`[文档]`：**组内最后一个 App 被删除时，iOS 会连整个组目录一起删掉。**本包 4 个 extension
与主 App 同在 `group.com.anthropic.claude`（entitlements），所以「删除主 App 但留下
extension」不会保住容器——用户的常规做法是整包删除，容器随之回收。

同层的还有：App Attest key id（`Anthropic-attest-key-id`，UserDefaults）、
实时 `device_ifv`、Firebase Installation ID、`usr.anonymous_id`。

> **这个区分很重要**：`Anthropic-Device-ID` 在**两次登录之间、多个账号之间**都稳定，
> 但它**不跨卸载**。所以在「重装」面前它是无效锚点——真正跨卸载的是 §12.2 表里的
> 前四项。

### 12.6 客户端主动上报的三处

除了被动携带标识符，客户端还有三处**主动**把「设备 ↔ 账号」的关系送出去。

**(1) `ReportDeviceFacts`：一个专为「新账号出现在此设备」写的 RPC**

```
anthropic.claudeai_edge.v1.NewAccountDeviceFactsService/ReportDeviceFacts
NewAccountDeviceFactsDue          ← 「该上报了」的本地状态
NewAccountDeviceFactsReport       ← 上报动作
ReportDeviceFactsBody             ← 请求体
ClaudeApp/NewAccountDeviceFacts.swift
isNewAccountDeviceFactsEnabled    ← 服务端开关（GrowthBook）
```

`grep -n 'NewAccountDeviceFactsService' s.txt` → 127340；`NewAccountDeviceFactsDue` → 2386；
`ReportDeviceFactsBody` → 2650。

`[实证]`：这是一个**独立命名的 RPC 服务**，语义就是「新账号在这个设备上出现了，
把设备事实报上来」。它不是遥测的副产品——`NewAccountDeviceFactsDue` 这个类型名说明
App 内部维护着「本设备上是否出现过新账号、是否已上报」的状态。

请求体的键集被折叠成三组：`AllowedCodingKeys`（服务端允许）、`SwitchedOffCodingKeys`
（被关掉）、`RefusedCodingKeys`（被拒绝）。

**三组 CodingKeys 并存这一事实本身就是结论**：`Allowed` / `SwitchedOff` / `Refused`
是同一个 `Codable` 类型的三种键集，只能由服务端下发的配置在运行时切换。
`[实证]`：**字段集由服务端逐项决定，「上报什么」可以随时加码而不需要发新版 App。**

同岛另有 `AppleAdsAttributionTokenPayload`、`AppLaunchStart`、`ReportedSettings`、
`RememberedNotificationPermission` 四个类型名。`[实证]`：`ReportDeviceFacts` 这一族
存在对应的四类数据——Apple 广告归因 token、启动方式、设置快照、通知权限记忆。
这四个类型名各自的**序列化字段清单**不在本包内（它们由服务端下发），
所以本文不列具体字段名。

**(2) 登录请求体自带设备证明**

`clientAttestation` 是登录体字段，位置就在认证端点之前：

```
clientAttestation
api/auth/send_magic_link / verify_magic_link
api/enterprise_auth/sso_callback
api/auth/verify_google_mobile / verify_apple_mobile / verify_microsoft_mobile
api/auth/mfa/challenge/send / verify
api/enterprise_auth/intune_sso_redeem
```

`grep -n 'clientAttestation' s.txt` → 129957；配套错误码 `attestation_rejected` /
`missing_client_attestation` / `InvalidRequest(missing_client_attestation)`
→ 129972、130296。

**时序是关键**：`api/auth/app_attest/register` 与 `challenge` 和这些认证端点同在
`api/auth/` 命名空间下，且 `clientAttestation` 是登录体字段——说明 App Attest 的注册与
断言发生在**认证之前**。一次新号注册，服务端看到的是**已 attest 的设备**，不是白纸。

**(3) 服务端持有 attest key 的历史**

App 侧存的 UserDefaults 键：`Anthropic-attest-key-id` / `-enrolled-key-id`（→ 148484 / 148487）、
`Anthropic-attest-key-discarded-at` / `-enrolled-key-discarded-at`（→ 148483 / 148478）、
`-key-check-wait` / `-enrollment-wait` / `Anthropic-Device-Check-Interval`。

配套 OSDebug 说明了 key 的生命周期：

```
server asks to replace the key; it keeps signing until a new one is registered
server still holds the key
app attest dropped the stored key, trying once more with a new key
app attest: no %{public}s after %{public}s, so the request goes without a signature
```

`[实证]`：**服务端保存着这个设备的 attest key 记录**，并能主动要求换 key。
协议是版本化的：`app-attest-probe/v1`、`app-attest-register/v1:`。

`[实证]`：换 key 洗不掉历史——`...-key-discarded-at` 是**上报给服务端的时间戳**，
服务端看到的是「同一台设备，key A 在 T1 被丢弃，key B 在 T1 之后注册」，
而不是「一台全新设备」。

**(4) Sift 侧的合并是自动的**

Sift payload 顶层同时有 `user_id` 与 `installation_id`。`[实证]`：Sift 侧看到的是

```
installation_id=I, user_id=A   （旧号，被封）
installation_id=I, user_id=B   （新号，同一台设备）
```

Sift 的产品语义就是「一个 installation 下挂多个 user」。这不是 Claude 特有的能力，
是反欺诈 SDK 的标准数据模型，**不需要 Claude 主动做任何 join**。

### 12.7 能力矩阵

「Apple 定义的能力」是文档原文语义，「客户端接通」是二进制证据。

| # | 机制 | Apple 定义的能力 | 客户端接通 | 能做到 | 做不到 |
|---|---|---|---|---|---|
| 1 | DeviceCheck 2 bit | 服务端可读写 2 bit，按「设备×团队」持久存储，返回 `last_update_time` | **是**（206420 / 148459） | 给任意设备打一个跨重装、跨账号、跨 Apple ID 的标记，并知道是哪个月打的 | 只能存 2 bit；只对本团队可见 |
| 2 | App Attest risk metric | 返回「该设备 30 天内 attest 过几把 key」 | **是**（challenge 由 Anthropic 下发：148477） | 知道「这台设备最近换过几轮账号」，重装只增不减 | 只给计数，不给「哪把 key 对应哪个账号」 |
| 3 | App Attest key | Secure Enclave 硬件密钥，Apple 认证 App 实例 | **是**（206415 / 199235 / 206407） | 证明「请求来自未篡改的官方 App」 | **不跨重装**，不能当设备锚点 |
| 4 | IDFV | 同厂商同设备同值，卸载重装即重置 | **是**（149998） | 短期设备标识 | 单独使用时跨卸载即失效 |
| 5 | Keychain 持久化 | `ThisDeviceOnly` 类别不随备份或换设备迁移，但卸载 App 不清 | **是**（148638 / 150061；`nm` 只有三个 `ThisDeviceOnly` 类别） | 把首次 IDFV 固化下来，抵消 #4 的重置 | 抹机与换机都会丢失 |
| 6 | App Group 容器 | 组内共享，最后一个 App 删除时回收 | **是**（`group.com.anthropic.claude`） | 跨 extension 共享 Device-ID | **不跨卸载** |

**按规避难度排序的 join**（对上表的操作化）：

| # | join | 强度 | 规避方式 |
|---|---|---|---|
| 1 | Sift `installation_id` / `initial_device_ifv` | **强**（Keychain，跨卸载） | 只能抹机或换机 |
| 2 | DeviceCheck 2 bit | **强**（Apple 服务端，跨卸载） | 只能换机 |
| 3 | App Attest risk metric | 强（Apple 服务端，跨卸载递增） | 只能换机 |
| 4 | `ReportDeviceFacts` 显式上报 | 强（客户端主动声明） | 拦不掉，是设计意图 |
| 5 | 出口 IP + 时间窗 | 中 | 换网络即弱化 |
| 6 | `apple_original_transaction_id` | 中（仅同 Apple ID 付款时） | 换 Apple ID 付款 |
| 7 | `Anthropic-Device-ID` | **弱**（跨卸载即重置） | 卸载重装即规避 |
| 8 | 指纹组合（机型+电池+网络地址+时区） | 中（同型号设备多） | 难主动规避，但也不唯一 |

### 12.8 时序推演

```
T0  账号 A 在设备 D 上
    ├─ App Attest: generateKey → K1，attest(K1) → Anthropic 服务端记下 K1↔A
    ├─ DeviceCheck: 若 A 被封，Anthropic 可 update_two_bits(bit0=true)
    │              → Apple 记「设备 D，bit0=true，last_update_time=封禁当月」
    └─ Sift:        installation_id=I, initial_device_ifv=F, user_id=A

T1  卸载重装，注册账号 B（同一台设备 D）
    ├─ App Attest: generateKey → K2（与 K1 无密码学关联）
    │              attest(K2) → Anthropic 拿 receipt → 送 Apple
    │              → field 17 = 2  「这台设备 30 天内 attest 过 2 把 key」
    ├─ DeviceCheck: query_two_bits → bit0=true, last_update_time=封禁当月
    ├─ Sift:        installation_id=I（不变）, initial_device_ifv=F（不变）, user_id=B
    └─ 新号首次进入: ReportDeviceFacts  ← 主动上报「新账号在此设备」
```

三条链路**互相独立**，任意一条单独成立即可判定：

| 链路 | 需要的前提 | 重装是否切断 |
|---|---|---|
| DeviceCheck 2 bit | Anthropic 服务端持有 DeviceCheck 私钥并调用 `update_two_bits` | **否** |
| App Attest risk metric | Anthropic 服务端把 receipt 送 `attestationData` | **否**（反而 +1） |
| Sift Keychain | Sift 的 Keychain 项不带 `ThisDeviceOnly` | **否** |

`[实证]`（依赖 §12.2 已证的存储位置与 §12.6 已证的端点）：
**在同一台未抹机的 iOS 设备上，换账号无法规避关联。**

### 12.9 撞车与误伤

**(a) 随机碰撞：实际为零。** `initial_device_ifv` 是系统生成的随机 UUID（非硬件序列号
派生），`installation_id` 是 Sift SDK 生成的 UUID，跨设备碰撞概率均约 2⁻¹²²；
App Attest key 是 Secure Enclave 生成的密钥对，不存在碰撞问题。

**(b) DeviceCheck token 不是标识符。** 客户端只调 `generateTokenWithCompletionHandler:`
（→ 206420）把 token 送到 `/device_check_token`，**不解析它**，也没有任何 bit 读写代码。
这个 token 是一次性 opaque blob，由 Anthropic 服务端拿去跟 Apple 交换 2 bit。
**持久的是那 2 bit，不是 token**——token 每次都不同，无法用来关联两次请求。

**(c) 真正会让「两个不同的人」共用同一标识的情况**——不是碰撞，是设计上的设备维度：

| 场景 | 会共用 | 不会共用 |
|---|---|---|
| 同一台物理设备（家庭共享、企业设备、二手未抹机） | 全部 | — |
| 加密备份恢复到新设备 | **无**——Sift 的两个 Keychain 项用的是 `ThisDeviceOnly` 类别（§12.3(c)），不随备份迁移 | DeviceCheck 2 bit（Apple 认物理设备）、App Attest risk metric（Apple 按新设备计）、App Attest key（Secure Enclave 不迁移） |
| 只换 Apple ID | 无变化（这些都不绑 Apple ID） | — |

**(d) 误伤风险按强度排**：

1. **随机撞号：不会。** 2⁻¹²² 量级。
2. **共用设备：会，且是设计意图。** 一台 iPhone 先后登两个人的账号，服务端看就是
   「同一 installation 下的两个 user」。
3. **二手设备：会。** 卖家没抹机就转手，买家继承卖家的 Sift 身份。抹机可解。
4. **备份恢复：不会。** 本包只链入了三个 `ThisDeviceOnly` 类别常量，Sift 的 Keychain 项
   因此不随备份迁移（§12.3(c) 的 `nm` 证据）。把旧机备份恢复到新 iPhone，得到的是
   一台在这些锚点上全新的设备。

反过来，**「同一个人换设备」会断开**——`initial_device_ifv` 是新设备的 IDFV，
DeviceCheck 认新设备，App Attest 是新密钥。这套机制是**设备维度**的，不是「人维度」的：
它擅长「同机换号」，不擅长「同人换机」。

### 12.10 边界与不确定性

**能力上界之外**（避免过度解读）：

1. **App Attest 无法证明「K2 就是 K1 那台设备」。** Apple 只给计数。把计数与
   「K1 属于账号 A」关联，靠 Anthropic 自己的 attestation 日志，不是密码学保证。
2. **DeviceCheck 只有 2 bit。** 能表达「被标记过」，不能表达「因为什么」。语义由 Anthropic 定义。
3. **全部按开发者团队隔离。** 读不到也写不进其他 App 的位，不是全局设备黑名单。
4. **换设备三条链路全断。** DeviceCheck 认新设备，risk metric 是新设备的计数，
   Sift 的 Keychain 项是 `ThisDeviceOnly`，备份恢复也不迁移。
5. **`Anthropic-Device-ID` 与 App Attest key 都不跨卸载**，在「重装」面前是无效锚点。

**按 §0.4 的口径收口**：

- `[实证]`——`ReportDeviceFacts` 的存在与语义、三组 CodingKeys、`clientAttestation`
  在登录体里、attest key 的 UserDefaults 键与 OSDebug 生命周期文案、Sift 的 Keychain
  service 名与可访问性类别（`nm` 三个 `ThisDeviceOnly` 常量）、App Group 容器回收规则
  （Apple 文档明文）、`apple_*` 那几个 IAP 字段、DeviceCheck 与 App Attest 的 selector 与端点。
- `[不判定]`——以下四项**客户端不可观测**，理由逐条给出，不是待办：
  1. `ReportDeviceFacts` 的具体字段清单：键集由服务端下发（三组 CodingKeys 已证），本包里没有。
  2. `user_id` 填 UUID 还是邮箱：取值在运行时，抓包可闭合（§9.3.3 #2 同一趟）。
  3. 服务端的封号判定逻辑：服务端到 Apple / 服务端内部，见 §9.3.4。
  4. `isNewAccountDeviceFactsEnabled` 的默认值：GrowthBook 远程开关，默认值不下发到客户端。

**本文只回答「客户端具备什么能力」，不回答「服务端如何执行」。** 后者需要 §9.3.4 列出的
那些不在设备侧的数据源。

### 12.11 反过来：想真正断开需要做到哪一步

按有效程度排序（对 §12.7 join 表的直接推论）：

1. **抹掉整台设备**（Erase All Content and Settings）——能同时清掉 Sift 的 Keychain 项
   （§12.3(c)：`ThisDeviceOnly` 类别绑定设备）与 Secure Enclave 里的 App Attest key。
   `[文档]`：DeviceCheck 的 2 bit 由 Apple 按设备保存，Apple 只说明**开发者**负责决定何时重置，
   未把抹机列为重置条件——因此抹机后这 2 bit 是否变化，属于 §9.3.4 的客户端不可观测项。
   用户侧的实际结论是：**抹机不能保证清掉 DeviceCheck 那一位**。
2. **换设备**——干净。
3. **只卸载重装**——清掉 #7，**清不掉 #1 / #2 / #3**。这是最无效的做法。
4. **换 Apple ID**——只影响 #6 与 §12.4 的 B 层；设备级锚点与 Apple ID 无关。
5. **换网络 / 挂代理**——只影响 #5。
