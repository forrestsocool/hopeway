"""Config and options flow for the Hopeway integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    DEFAULT_PASSWORD,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .protocol import (
    HopewayAuthError,
    HopewayClient,
    HopewayConnectionError,
    HopewayError,
    HopewayProtocolError,
)


def _user_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): selector.TextSelector(),
            vol.Required(
                CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=65535, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, DEFAULT_PASSWORD)
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Optional(
                CONF_NAME, default=defaults.get(CONF_NAME, "")
            ): selector.TextSelector(),
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=MAX_SCAN_INTERVAL,
                    step=5,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


class HopewayConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a Hopeway camera config flow."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the camera address and local password."""

        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            password = str(user_input[CONF_PASSWORD])
            client = HopewayClient(host=host, port=port, password=password)
            try:
                info = await client.async_test_connection()
            except HopewayAuthError:
                errors["base"] = "invalid_auth"
            except HopewayConnectionError:
                errors["base"] = "cannot_connect"
            except (HopewayProtocolError, HopewayError):
                errors["base"] = "unknown"
            except Exception:  # noqa: BLE001 - config flow must not crash
                errors["base"] = "unknown"
            else:
                mac = str(info.get("ipc_mac") or "").replace(":", "").lower()
                unique_id = mac or f"{host.lower()}:{port}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                name = str(user_input.get(CONF_NAME) or "").strip()
                title = name or self._title_from_info(info, host)
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_PASSWORD: password,
                        CONF_NAME: name,
                    },
                    options={
                        CONF_SCAN_INTERVAL: int(
                            user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                        )
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication for a camera whose password changed."""

        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new local password."""

        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            password = str(user_input[CONF_PASSWORD])
            client = HopewayClient(
                host=entry.data[CONF_HOST],
                port=entry.data.get(CONF_PORT, DEFAULT_PORT),
                password=password,
            )
            try:
                await client.async_test_connection()
            except HopewayAuthError:
                errors["base"] = "invalid_auth"
            except HopewayConnectionError:
                errors["base"] = "cannot_connect"
            except HopewayError:
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_PASSWORD: password},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    @staticmethod
    def _title_from_info(info: dict[str, Any], host: str) -> str:
        model = str(info.get("ipc_module") or "HW-263")
        mac = str(info.get("ipc_mac") or "").replace(":", "")
        suffix = mac[-4:].upper() if mac else host
        return f"Hopeway {model} ({suffix})"

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> HopewayOptionsFlow:
        return HopewayOptionsFlow()


class HopewayOptionsFlow(OptionsFlowWithReload):
    """Options for an existing Hopeway camera."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_SCAN_INTERVAL,
                        default=self.config_entry.options.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=MAX_SCAN_INTERVAL,
                            step=5,
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    )
                }
            ),
        )
