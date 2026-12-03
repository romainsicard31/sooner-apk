"""L'état de chaque « Au quotidien » (et, pour un cycle en cours, l'heure de fin prévue)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .entite import EntiteSooner, ajouter_au_fil

ATTRIBUTS = (
    "titre",
    "famille",
    "libelle",
    "moment",
    "moments",
    "repos",
    "depuis",
    "fin",
    "reste_min",
    "par",
    "heure",
    "fait_aujourdhui",
    "prochain",
    "restants",
    "elements",
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, ajouter: AddEntitiesCallback) -> None:
    def fabrique(c, note_id: str, n: dict[str, Any]):
        entites = [CapteurEtat(c, note_id)]
        if n.get("famille") == "cycle":
            entites.append(CapteurFin(c, note_id))
        return entites

    ajouter_au_fil(entry, ajouter, fabrique)


class CapteurEtat(EntiteSooner, SensorEntity):
    """« Lancé », « à faire », « fait », « 2 à prendre »… ; le texte complet est dans l'attribut « libelle »."""

    _attr_name = "État"
    _attr_icon = "mdi:calendar-check-outline"

    def __init__(self, c, note_id: str) -> None:
        super().__init__(c, note_id, "etat")

    @property
    def icon(self) -> str:
        return {"cycle": "mdi:sync", "rappel": "mdi:bell-outline", "liste": "mdi:format-list-checks"}.get(
            self.note.get("famille", ""), "mdi:calendar-check-outline"
        )

    @property
    def native_value(self) -> str | None:
        etat = self.note.get("etat")
        return str(etat)[:250] if etat is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {k: self.note[k] for k in ATTRIBUTS if k in self.note}


class CapteurFin(EntiteSooner, SensorEntity):
    """L'heure de fin prévue du moment en cours (« Lancé » de 2 h 30 → fin vers 23 h 40) ; vide sinon."""

    _attr_name = "Fin prévue"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:timer-sand"

    def __init__(self, c, note_id: str) -> None:
        super().__init__(c, note_id, "fin")

    @property
    def native_value(self) -> datetime | None:
        fin = self.note.get("fin")
        return dt_util.parse_datetime(fin) if fin else None
