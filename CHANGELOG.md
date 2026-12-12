# Changelog

## 1.1.0 (2026-12-12)

新增重启按钮，并明确 IR-Cut 开关需要重启才生效。

- 新增 `button` 平台实体「重启摄像头 / Reboot」（`ButtonDeviceClass.RESTART`、
  `EntityCategory.CONFIG`），通过 ONVIF `tds:SystemReboot`
  （`http://<host>:16161/onvif/device_service`）重启摄像头；纯标准库 `asyncio`
  实现，不引入新的 pip 依赖，也不需要 ONVIF 账号。
- 将滤光片开关显示名改为「滤光片反转（需重启生效）」/
  `IR-Cut Reverse (Reboot Required)`；`unique_id`（`<entry_id>_ir_cut`）保持不变，
  已有实体和自动化不受影响。
- 在 `README.md` 与 `docs/protocol.md` 说明：`ircut_reverse` 只在启动时读取，
  在线写入后必须重启摄像头才生效；51503 协议没有任何重启指令。
- 新增离线单元测试：ONVIF 请求构造、HTTP/SOAP 响应解析、异常映射，以及重启按钮
  的实体属性与按下行为。
- 文档示例脱敏：改用 RFC 5737 文档地址、占位 MAC 与占位 SSID。

## 1.0.0 (2026-12-12)

首个 HACS 发行版。

- 通过 TCP `51503` 的本地 JSON 协议读取 Hopeway HW-263 状态。
- 提供电量、Wi-Fi、IP/MAC、固件、型号、SD 卡、移动侦测灵敏度等传感器。
- 提供移动侦测、报警语音、红外灯、状态指示灯、IR-Cut 开关。
- 支持 UI 配置、选项修改轮询间隔、密码变更后的 reauth。
- 提供诊断信息（自动隐藏本地密码）。
- 附带只读探针与离线协议单元测试。
