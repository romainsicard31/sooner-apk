"""Relier Home Assistant à Sooner : coller le code de liaison affiché dans Sooner (Réglages › Home Assistant)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ApiSooner, ErreurSooner, lire_code
from .const import CONF_CLE, CONF_URL, DOMAIN


class FluxSooner(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, saisie: dict[str, Any] | None = None) -> ConfigFlowResult:
        erreurs: dict[str, str] = {}
        details = ""
        if saisie is not None:
            try:
                url, cle = lire_code(saisie["code"])
                notes = await ApiSooner(async_get_clientsession(self.hass), url, cle).etat()
            except ErreurSooner as err:
                erreurs["base"] = "refus"
                details = str(err)
            else:
                await self.async_set_unique_id(cle.split(".", 1)[0])
                self._abort_if_unique_id_configured(updates={CONF_URL: url, CONF_CLE: cle})
                return self.async_create_entry(
                    title=f"Sooner ({len(notes)} au quotidien)", data={CONF_URL: url, CONF_CLE: cle}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=erreurs,
            description_placeholders={"details": details},
        )
