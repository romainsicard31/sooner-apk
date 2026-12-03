"""Les moments d'un cycle (« À lancer », « Lancé », « Propre »…) : choisir le moment en cours."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entite import EntiteSooner, ajouter_au_fil


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, ajouter: AddEntitiesCallback) -> None:
    def fabrique(c, note_id: str, n: dict[str, Any]):
        return [Moment(c, note_id)] if n.get("famille") == "cycle" else []

    ajouter_au_fil(entry, ajouter, fabrique)


class Moment(EntiteSooner, SelectEntity):
    _attr_name = "Moment"
    _attr_icon = "mdi:format-list-numbered"

    def __init__(self, c, note_id: str) -> None:
        super().__init__(c, note_id, "moment")

    @property
    def options(self) -> list[str]:
        return [str(m) for m in self.note.get("moments") or []] or ["—"]

    @property
    def current_option(self) -> str | None:
        etat = self.note.get("etat")
        return str(etat) if etat in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.agir("etape", self.note_id, etape=self.options.index(option))
