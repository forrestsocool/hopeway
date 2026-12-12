# Hopeway Camera for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![GitHub Release](https://img.shields.io/github/v/release/forrestsocool/hopeway)](https://github.com/forrestsocool/hopeway/releases)
[![Validate](https://github.com/forrestsocool/hopeway/actions/workflows/validate.yml/badge.svg)](https://github.com/forrestsocool/hopeway/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/forrestsocool/hopeway)](LICENSE)

纯本地、无云依赖的 **Hopeway HW-263** 摄像头 Home Assistant 自定义集成。通过摄像头
TCP `51503` 的私有 JSON 协议读取状态并控制常用功能。需要 Home Assistant
**2024.12** 或更高版本。

> **不提供 `camera` 实体。** 视频画面继续由 Frigate / go2rtc 负责；本集成只做状态、
> 传感器和开关，避免和 Frigate 争抢 RTSP 会话。

已在 `Hopeway HW-263`（固件 `0.1.3623-20230712`，`prod_sub_model=miniq18`）上实测。

## 一键安装到 HACS

点击下面的按钮，Home Assistant 会直接打开 HACS 中的本仓库页面：

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=forrestsocool&repository=hopeway&category=integration)

如果按钮没有反应，请确认：

1. Home Assistant 已安装 [HACS](https://hacs.xyz/docs/use/download/download/)；
2. 已安装并启用 **My Home Assistant** 集成（默认随 HA 提供）；
3. 浏览器能访问你的 Home Assistant 地址。

也可以手动添加：**HACS → 集成 → 右上角 ⋮ → 自定义存储库**，填入
`https://github.com/forrestsocool/hopeway`，类别选择 **Integration**，然后下载并重启
Home Assistant。

> **从手动安装迁移到 HACS：** 如果 `/config/custom_components/hopeway/` 已存在手动
> 复制的版本，请先删除该目录并重启 HA，再通过 HACS 安装，避免 HACS 无法接管更新。

## 功能

| 平台 | 实体 | 说明 |
|---|---|---|
| `binary_sensor` | Connectivity | 最近一次本地轮询是否成功 |
| `sensor` | Battery | 摄像头电量（%） |
| `sensor` | Wi-Fi SSID | 当前连接的 2.4G SSID（协议内为 Base64） |
| `sensor` | IP address / MAC address / Firmware / Model | 诊断信息 |
| `sensor` | SD card status | `no_card` / `normal` / `formatting` / `error` |
| `sensor` | Motion sensitivity | 当前移动侦测灵敏度（1–3，只读诊断） |
| `switch` | Motion detection | 移动侦测报警开关 |
| `switch` | Alarm voice | 摄像头本地报警语音开关 |
| `switch` | Infrared LED | 红外补光灯开关 |
| `switch` | Status LED | 状态指示灯开关 |
| `switch` | IR-Cut Reverse (Reboot Required) | 滤光片反转，写入 `ircut_reverse`，**重启摄像头后生效** |
| `button` | Reboot / 重启摄像头 | 通过 ONVIF `tds:SystemReboot` 重启摄像头 |

所有实体归到同一个 HA 设备下，设备信息包含型号、固件、MAC 和配置 URL。

## 配置

安装并重启后，进入 **设置 → 设备与服务 → 添加集成 → Hopeway Camera**，填写：

| 字段 | 默认值 | 说明 |
|---|---|---|
| Host | — | 摄像头局域网 IP，例如 `192.0.2.10` |
| TCP port | `51503` | 摄像头本地控制端口 |
| Camera local password | `123` | 摄像头设置里的**本地密码**，不是 Hopeway 云账号密码 |
| Name | 自动生成 | 可选，自定义设备名称 |
| Poll interval | `30` 秒 | 10–300 秒，可在集成选项中修改 |

修改摄像头本地密码后，HA 会提示重新验证（reauth）。

## 选项

在集成条目上点击 **配置**，可修改轮询间隔（10–300 秒，步进 5 秒）。修改后集成会
自动重新加载。

## 协议与开发

协议细节、请求字段、已实现命令和示例响应见
[docs/protocol.md](docs/protocol.md)。

只读探针（不需要安装 Home Assistant）：

```bash
python tools/probe.py 192.0.2.10 --password 123
```

离线单元测试：

```bash
python -m pytest -q
```

## 重启摄像头

`button.*_reboot`（中文名「重启摄像头」）通过摄像头 ONVIF 设备服务
`http://<host>:16161/onvif/device_service` 调用 `tds:SystemReboot`，这是 HW-263 上
**唯一实测可用的重启方式**：TCP `51503` 私有协议没有重启指令（`SetReboot`、
`Reboot`、`SetSystemReboot` 等均返回空响应）。

实测（固件 `0.1.3567-20230524`）：摄像头返回 `200` 与
`Rebooting in 60 seconds.`，随后约 1 秒内离线，15–30 秒后重新上线。集成会把实体
标记为不可用，并在下一次轮询成功后自动恢复。按钮属于 `CONFIG` 类别，使用纯标准库
`asyncio` 实现，不引入新的 pip 依赖，也不需要 ONVIF 账号（该端口接受匿名调用）。

## 滤光片反转（需重启生效）

`switch.*_ir_cut` 写入 `GetIpcIniConfig` 的 `ircut_reverse` 字段。该字段**只在
摄像头启动时读取**，在线写入不会立即移动滤光片，必须再按一次「重启摄像头」
（或断电重启）才会生效。因此实体显示名已改为「滤光片反转（需重启生效）」/
`IR-Cut Reverse (Reboot Required)`；`unique_id` 与已有 `entity_id` 保持不变，
老用户升级后无需重新配置。

## 限制与注意事项

- **没有 `camera` 实体**，这是刻意设计；请让 Frigate 继续使用 RTSP。
- **IR-Cut 字段说明**：该固件没有单独的 `ircut` 电源字段，而是通过
  `GetIpcIniConfig` / `SetIpcIniConfig` 的 `ircut_reverse` 控制滤光片方向。
  `switch.*_ir_cut` 对该字段做 0/1 切换，并在轮询时读回状态；**写入后需重启摄像头
  才生效**，详见上文。
- 摄像头同一时间只建议一个本地控制连接；集成内部用锁串行化所有请求。
- 不同固件可能裁剪部分可选命令；可选查询失败时只影响对应实体，不会让整个集成离线。
- 摄像头返回的 `ipc_name` 可能是 GBK 字节，HA 中会回退到配置名称/型号。
- 默认密码 `123` 不安全，建议在摄像头 App 中修改本地密码后，在 HA 重新验证。
- 本集成不访问 Hopeway 云，不需要云账号，也不影响 Frigate 的 RTSP 拉流。

## 故障排查

| 现象 | 排查方向 |
|---|---|
| 添加集成时报 `cannot_connect` | 确认 HA 能访问摄像头 IP 的 TCP `51503`；检查端口是否被改动 |
| 报 `invalid_auth` | 使用摄像头 App 中的**本地密码**，不是云账号密码 |
| 所有实体不可用 | 查看 HA 日志中 `hopeway` 相关错误；确认摄像头在线 |
| 部分实体未知 | 固件可能不支持对应可选命令，属正常降级 |
| HACS 按钮打不开 | 检查 My Home Assistant 集成与 HACS 是否正常；改用“自定义存储库”手动添加 |

## English quick start

A local-only Home Assistant integration for the **Hopeway HW-263** camera. It talks
to the camera's private JSON protocol on TCP `51503` and exposes battery, network,
storage, motion and LED controls. It intentionally does **not** create a `camera`
entity — keep using Frigate/go2rtc for video.

Click the **Open in HACS** badge above, or add
`https://github.com/forrestsocool/hopeway` as a custom HACS repository
(category: Integration), download it, restart Home Assistant, then add the
**Hopeway Camera** integration.

## 许可证

[MIT](LICENSE)。本项目与 Hopeway 官方无关，协议字段来自对设备本地流量的分析。

