# Hopeway 本地协议说明

本文档记录 Hopeway HW-263 在 TCP `51503` 上使用的私有 JSON 协议，以及本集成
实现的命令。协议没有公开文档，字段来自对设备本地流量的分析，可能随固件变化。

## 连接与分帧

```text
TCP connect host:51503
write  compact_json + "\r\n\r\n"
read   JSON object (no delimiter; connection stays open)
close
```

摄像头返回的 JSON 后**不会**跟 `\r\n\r\n`，也不会主动关闭连接。客户端在每次
`read()` 后尝试 `json.loads()`，解析成功即结束，因此不会等待超时。集成对每次
请求单独建立连接，并用 `asyncio.Lock` 串行化所有请求。

## 请求字段

```json
{
  "msg_index": 16,
  "msg_name": "GetIpcInfo",
  "ipc_pwd": "E6D0987AA437D1C4F8177C683036938B",
  "msg_type": 0
}
```

`ipc_pwd` 计算方式：

```text
UPPER(HEX(MD5("GuE^T!#(*dfgh58" + local_password)))
```

默认密码 `123` 的 proof 为 `E6D0987AA437D1C4F8177C683036938B`。盐值是厂商 App
中的协议常量，不是用户密钥。

## 已实现的命令

| `msg_name` | `msg_index` | 用途 |
|---|---:|---|
| `GetIpcInfo` | `0x10` | 设备、网络、电量、报警状态；`msg_type=0` 为完整信息 |
| `GetMdSwitch` | `0x22` | 移动侦测开关、灵敏度、报警时间段 |
| `SetMdSwitch` | `0x23` | 设置 `motion_detect` / `alarm_voice` 等 |
| `GetSdRecord` | `0x13` | SD 卡和录像状态 |
| `GetMiniIpcLed` | `0x2B` | 红外灯、指示灯状态 |
| `SetMiniIpcLed` | `0x2A` | 设置 `infrared_led` / `indicator_led` |
| `GetIntelligentConf` | `0x26` | 智能移动侦测/跟踪配置（目前只读） |
| `GetIpcIniConfig` | `0x20` | 摄像头 INI 配置；含 `ircut_reverse` 滤光片字段 |
| `SetIpcIniConfig` | `0x21` | 写 `ircut_reverse`，控制 IR-Cut 滤光片位置 |

`GetIpcInfo` 的 `msg_type` 常见值：

- `0`：完整设备信息
- `1`：预置位
- `2`：抗闪烁
- `3`：移动侦测配置
- `5`：部分机型返回电源信息
- `7`：部分机型返回扩展信息

## 示例响应

```json
{
  "msg_name": "GetIpcInfo",
  "ret": 0,
  "ret_desc": "get info ok",
  "ipc_mode": "station",
  "sta_essid": "ZXhhbXBsZS0yLjRH",
  "motion_detect": false,
  "alarm_voice": false,
  "ipc_name": "...",
  "ipc_module": "HW-263",
  "ipc_version": "0.1.3567-20230524",
  "ipc_ip": "192.0.2.10",
  "ipc_mac": "02:00:00:00:00:01",
  "curr_battery": 100,
  "prod_sub_model": "miniq18"
}
```

> 以上为脱敏示例：`192.0.2.10` 属于 RFC 5737 文档网段，MAC 与 SSID 均为占位值。

`ret=0` 为成功，`ret=200` 也按成功处理以兼容旧固件；`ret=19000` 为密码错误
（`ret_desc` 里是 `passwrod error`，拼写来自固件）。其他 `ret` 视为协议错误。

## SD 卡状态

| 值 | 含义 |
|---:|---|
| `0` | `no_card` |
| `1` | `normal` |
| `2` | `formatting` |
| `3` | `error` |

## IR-Cut

该固件没有单独的 `ircut` 电源字段，而是通过 `GetIpcIniConfig` /
`SetIpcIniConfig` 的 `ircut_reverse` 控制滤光片方向。集成中的
`switch.*_ir_cut` 对该字段做 0/1 切换，并在轮询时读回状态。

## 重启（ONVIF SystemReboot）

TCP `51503` 协议**没有**重启指令：`SetReboot`、`Reboot`、`SetSystemReboot`、
`DeviceReboot`、`SetRestart`、`Restart` 在 HW-263 上均返回空响应。真正可用的是
ONVIF 设备服务：

```text
POST http://<host>:16161/onvif/device_service
Content-Type: application/soap+xml; charset=utf-8

<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
  <soap:Body><tds:SystemReboot/></soap:Body>
</soap:Envelope>
```

该端口接受匿名请求，不需要 WS-Security。实测响应：

```xml
<tds:SystemRebootResponse>
  <tds:Message>Rebooting in 60 seconds.</tds:Message>
</tds:SystemRebootResponse>
```

`Rebooting in 60 seconds.` 只是固定文案：摄像头约 1 秒内即离线，15–30 秒后重新
上线（固件 `0.1.3567-20230524`，连续两次实测离线 14.5 s / 28.0 s）。集成中的
`button.*_reboot` 就是调用该接口，实现见 `custom_components/hopeway/onvif.py`。

## 安全说明

- 协议为局域网明文 JSON，密码 proof 可被重放；请只在可信局域网使用。
- 默认密码 `123` 不安全，建议在摄像头 App 中修改本地密码后，在 HA 重新验证。
- 本集成不访问 Hopeway 云，不需要云账号，也不影响 Frigate 的 RTSP 拉流。
