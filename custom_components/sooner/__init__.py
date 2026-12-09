"""Sooner : les « Au quotidien » dans Home Assistant.

Chaque « Au quotidien » devient un appareil, avec son état, et selon sa famille un bouton (« Fait », « Étape
suivante ») et une liste de moments. Un « Au quotidien » créé plus tard dans Sooner apparaît tout seul à la
mise à jour suivante (toutes les 5 minutes) ; un supprimé disparaît (absent de deux relevés réussis de suite).
"""

from __future__ import annotations

from datetime import timedelta
import logging
import unicodedata
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiSooner, ErreurSooner
from .const import CONF_CLE, CONF_URL, DOMAIN, INTERVALLE_SECONDES, PLATEFORMES

_LOGGER = logging.getLogger(__name__)


class CoordinateurSooner(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Lit l'état de tous les « Au quotidien » chaque minute."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: ApiSooner) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=INTERVALLE_SECONDES),
        )
        self.api = api
        self.entry = entry
        self.absents: set[str] = set()  # appareils absents du dernier relevé réussi

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            return await self.api.etat()
        except ErreurSooner as err:
            raise UpdateFailed(str(err)) from err

    async def agir(self, action: str, note_id: str, **champs: Any) -> None:
        """Une action sur un « Au quotidien », puis une relecture immédiate."""
        try:
            await self.api.demander(action, note=note_id, **champs)
        except ErreurSooner as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_request_refresh()

    def trouver(self, nom: str) -> str:
        """L'identifiant d'un « Au quotidien » d'après son titre ou son identifiant (pour les actions)."""
        cible = _simplifier(nom)
        for note_id, n in (self.data or {}).items():
            if note_id == nom or _simplifier(n.get("titre", "")) == cible:
                return note_id
        return nom  # le relais cherchera lui-même (titre sans accents ni emoji)


def _simplifier(texte: str) -> str:
    t = unicodedata.normalize("NFD", texte or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return "_".join("".join(c if c.isalnum() and c.isascii() else " " for c in t).split())


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api = ApiSooner(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_CLE])
    coordinateur = CoordinateurSooner(hass, entry, api)
    await coordinateur.async_config_entry_first_refresh()
    entry.runtime_data = coordinateur

    @callback
    def _ranger() -> None:
        """Retire les appareils des « Au quotidien » supprimés dans Sooner.

        Seulement après deux relevés réussis de suite sans eux : une réponse incomplète ne doit jamais effacer
        des appareils (et leurs noms, pièces, automatisations).
        """
        if not coordinateur.last_update_success or not coordinateur.data:
            return
        registre = dr.async_get(hass)
        absents: set[str] = set()
        for appareil in dr.async_entries_for_config_entry(registre, entry.entry_id):
            ids = {i for (d, i) in appareil.identifiers if d == DOMAIN}
            if ids and not ids & coordinateur.data.keys():
                absents.add(appareil.id)
                if appareil.id in coordinateur.absents:
                    registre.async_remove_device(appareil.id)
        coordinateur.absents = absents

    entry.async_on_unload(coordinateur.async_add_listener(_ranger))
    await hass.config_entries.async_forward_entry_setups(entry, PLATEFORMES)
    _enregistrer_actions(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATEFORMES)


def _coordinateurs(hass: HomeAssistant) -> list[CoordinateurSooner]:
    return [
        e.runtime_data
        for e in hass.config_entries.async_entries(DOMAIN)
        if isinstance(getattr(e, "runtime_data", None), CoordinateurSooner)
    ]


def _enregistrer_actions(hass: HomeAssistant) -> None:
    """Actions utilisables dans les automatisations : sooner.fait, sooner.avancer, sooner.etape, sooner.ajouter."""
    if hass.services.has_service(DOMAIN, "fait"):
        return

    def fabrique(action: str, extra: dict[str, Any]):
        async def _action(appel: ServiceCall) -> None:
            coords = _coordinateurs(hass)
            if not coords:
                raise HomeAssistantError("Sooner n'est pas configuré.")
            c = coords[0]
            champs = {k: appel.data[k] for k in extra if k in appel.data}
            await c.agir(action, c.trouver(appel.data["note"]), **champs)

        return _action

    schemas = {
        "fait": {},
        "avancer": {},
        "etape": {vol.Required("etape"): cv.string},
        "ajouter": {vol.Required("texte"): cv.string},
    }
    for action, extra in schemas.items():
        hass.services.async_register(
            DOMAIN,
            action,
            fabrique(action, {str(k): v for k, v in extra.items()}),
            schema=vol.Schema({vol.Required("note"): cv.string, **extra}),
        )
