"""Le pont Sooner : le relais (Apps Script) lit et met à jour les « Au quotidien »."""

from __future__ import annotations

import base64
import json
from typing import Any

import aiohttp


class ErreurSooner(Exception):
    """Le relais a refusé la demande (le message est en français, prêt à afficher)."""


def lire_code(code: str) -> tuple[str, str]:
    """Le « code de liaison » affiché par Sooner : l'adresse du relais et la clé, ensemble."""
    texte = "".join(code.split())
    try:
        brut = base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))
        donnees = json.loads(brut.decode("utf-8"))
        url, cle = str(donnees["u"]), str(donnees["k"])
    except (ValueError, KeyError, TypeError) as err:
        raise ErreurSooner("Code de liaison illisible : recopie-le depuis Sooner.") from err
    if not url.startswith("https://script.google.com/") or "." not in cle:
        raise ErreurSooner("Code de liaison illisible : recopie-le depuis Sooner.")
    return url, cle


class ApiSooner:
    """Envoie une demande au relais et renvoie sa réponse."""

    def __init__(self, session: aiohttp.ClientSession, url: str, cle: str) -> None:
        self._session = session
        self._url = url
        self._cle = cle

    async def demander(self, action: str, **champs: Any) -> dict[str, Any]:
        corps = json.dumps({"cle": self._cle, "action": action, **champs}, ensure_ascii=False)
        try:
            # Apps Script répond par une redirection vers la réponse : aiohttp la suit (en GET).
            async with self._session.post(
                self._url,
                data=corps.encode("utf-8"),
                headers={"Content-Type": "text/plain;charset=utf-8"},
                allow_redirects=True,
                timeout=aiohttp.ClientTimeout(total=40),
            ) as rep:
                texte = await rep.text()
                if rep.status != 200:
                    raise ErreurSooner(f"Le relais a répondu {rep.status}.")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ErreurSooner(f"Le relais ne répond pas : {err}") from err
        try:
            reponse = json.loads(texte)
        except ValueError as err:
            raise ErreurSooner("Réponse inattendue du relais.") from err
        if not reponse.get("ok"):
            raise ErreurSooner(reponse.get("message") or "Le relais a refusé la demande.")
        return reponse

    async def etat(self) -> dict[str, dict[str, Any]]:
        """Les « Au quotidien », rangés par leur identifiant Sooner (stable même si le titre change)."""
        reponse = await self.demander("etat")
        return {str(n["id"]): n for n in (reponse.get("notes") or {}).values() if n.get("id")}
