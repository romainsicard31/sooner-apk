"""Un bouton par « Au quotidien » : « Fait » pour un rappel, « Étape suivante » pour un cycle."""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entite import EntiteSooner, ajouter_au_fil


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, ajouter: AddEntitiesCallback) -> None:
    def fabrique(c, note_id: str, n: dict[str, Any]):
        if n.get("famille") == "cycle":
            return [Bouton(c, note_id, "avancer", "Étape suivante", "mdi:skip-next")]
        if n.get("famille") == "rappel":
            return [Bouton(c, note_id, "fait", "Fait", "mdi:check")]
        return []

    ajouter_au_fil(entry, ajouter, fabrique)


class Bouton(EntiteSooner, ButtonEntity):
    def __init__(self, c, note_id: str, action: str, nom: str, icone: str) -> None:
        super().__init__(c, note_id, action)
        self._action = action
        self._attr_name = nom
        self._attr_icon = icone

    async def async_press(self) -> None:
        await self.coordinator.agir(self._action, self.note_id)
