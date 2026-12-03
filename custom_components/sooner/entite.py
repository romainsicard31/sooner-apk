"""Ce que partagent les entités d'un « Au quotidien » : l'appareil, et la disparition avec la note."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import CoordinateurSooner
from .const import DOMAIN

FAMILLES = {"cycle": "Cycle", "rappel": "Rappel", "liste": "Liste"}


class EntiteSooner(CoordinatorEntity[CoordinateurSooner]):
    """Une entité rattachée à un « Au quotidien » (un appareil par note)."""

    _attr_has_entity_name = True

    def __init__(self, coordinateur: CoordinateurSooner, note_id: str, suffixe: str) -> None:
        super().__init__(coordinateur)
        self.note_id = note_id
        self._attr_unique_id = f"{coordinateur.entry.entry_id}_{note_id}_{suffixe}"
        n = self.note
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, note_id)},
            name=n.get("titre") or "Au quotidien",
            manufacturer="Sooner",
            model=FAMILLES.get(n.get("famille", ""), "Au quotidien"),
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def note(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self.note_id, {})

    @property
    def available(self) -> bool:
        return super().available and self.note_id in (self.coordinator.data or {})


def ajouter_au_fil(
    entry: ConfigEntry,
    ajouter: AddEntitiesCallback,
    fabrique: Callable[[CoordinateurSooner, str, dict[str, Any]], list[Entity]],
) -> None:
    """Crée les entités des « Au quotidien » présents, puis de ceux qui apparaissent ensuite dans Sooner.

    Une note qui change de famille (une liste devenue cycle) reçoit ses nouvelles entités au passage."""
    coordinateur: CoordinateurSooner = entry.runtime_data
    deja: set[str] = set()

    @callback
    def _nouveaux() -> None:
        nouvelles: list[Entity] = []
        for note_id, n in (coordinateur.data or {}).items():
            for e in fabrique(coordinateur, note_id, n):
                if e.unique_id not in deja:
                    deja.add(e.unique_id)
                    nouvelles.append(e)
        if nouvelles:
            ajouter(nouvelles)

    _nouveaux()
    entry.async_on_unload(coordinateur.async_add_listener(_nouveaux))
