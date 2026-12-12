"""Constants for the Hopeway camera integration."""

from __future__ import annotations

DOMAIN = "hopeway"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_PASSWORD = "password"
CONF_NAME = "name"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 51503
DEFAULT_PASSWORD = "123"

# The camera's ONVIF device service, used only for SystemReboot.  It listens on
# a separate port and accepts anonymous requests.
ONVIF_PORT = 16161
ONVIF_DEVICE_SERVICE_PATH = "/onvif/device_service"

DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

# How long to skip polling after a reboot command.  The camera is back in
# 15-40 seconds in practice; staying quiet for a little longer keeps the
# expected downtime out of the Home Assistant log.
REBOOT_GRACE_SECONDS = 60

MANUFACTURER = "Hopeway"
DEFAULT_MODEL = "HW-263"

# The camera accepts one request per connection.  The vendor app waits up to
# 10 seconds for the response, but a LAN camera normally answers in <100 ms.
REQUEST_TIMEOUT = 8.0
MAX_RESPONSE_BYTES = 1024 * 1024

# Local JSON API command ids (msg_index values), recovered from the vendor app.
CMD_GET_IPC_INFO = 0x10
CMD_GET_SD_RECORD = 0x13
CMD_SET_SD_RECORD = 0x14
CMD_GET_IPC_INI_CONFIG = 0x20
CMD_SET_IPC_INI_CONFIG = 0x21
CMD_GET_MD_SWITCH = 0x22
CMD_SET_MD_SWITCH = 0x23
CMD_GET_MOTION_AREA = 0x24
CMD_SET_MOTION_AREA = 0x25
CMD_GET_INTELLIGENT_CONF = 0x26
CMD_SET_INTELLIGENT_CONF = 0x27
CMD_SET_MINI_IPC_LED = 0x2A
CMD_GET_MINI_IPC_LED = 0x2B

# GetIpcInfo msg_type values.
INFO_TYPE_ALL = 0
INFO_TYPE_PRESETS = 1
INFO_TYPE_ANTI_FLICKER = 2
INFO_TYPE_MOTION = 3

# GetSdRecord.card_status values.
SD_STATUS_UNKNOWN = -1
SD_STATUS_NO_CARD = 0
SD_STATUS_NORMAL = 1
SD_STATUS_FORMATTING = 2
SD_STATUS_ERROR = 3

SD_STATUS_NAMES: dict[int, str] = {
    SD_STATUS_NO_CARD: "no_card",
    SD_STATUS_NORMAL: "normal",
    SD_STATUS_FORMATTING: "formatting",
    SD_STATUS_ERROR: "error",
}

# Fixed salt used by the vendor's local password proof.  This is a protocol
# constant embedded in the Android APK, not a secret.
PASSWORD_SALT = "GuE^T!#(*dfgh58"
