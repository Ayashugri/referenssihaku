"""
Yksikkötestit agentille.

Ajo projektin juuresta:
    python -m pytest tests/test_agent.py -v

Testit eivät kutsu oikeaa kielimallia: sen tilalla on valefunktio, joka
palauttaa valmiin JSON-vastauksen. Testit ovat siis ilmaisia ja nopeita,
ja niillä voi varmistaa, että "keksityt" projektit jäävät kiinni.
"""

import json

import pandas as pd
import pytest

from src.agent import Agentti, VALITTAVIA, rakenna_viesti, tarkista_vastaus

EHDOKKAAT = pd.DataFrame([
    {"id": f"P00{i}", "nimi": f"Projekti {i}", "toimiala": "raide", "vuosi": 2020,
     "kaupunki": "Oulu", "laajuus_meur": float("nan") if i == 2 else 10.0,
     "rooli": "projektinjohto", "kuvaus": f"Kuvaus {i}."}
    for i in range(1, 6)
])


class ValeHaku:
    """Palauttaa aina samat 5 ehdokasta."""

    def hae(self, kysely, k=5):
        return EHDOKKAAT.head(k)


def vale_llm(vastaus):
    """Tekee valekielimallin, joka palauttaa annetun vastauksen JSON-tekstinä."""
    def llm(jarjestelmaohje, viesti):
        return json.dumps(vastaus)
    return llm


def vastaus(*idt):
    return {
        "valinnat": [{"id": i, "perustelu": "Sopii."} for i in idt],
        "referenssikappale": "Olemme toteuttaneet useita vastaavia hankkeita.",
    }


def test_viestissa_on_kaikki_ehdokkaat_ja_tarjouspyynto():
    viesti = rakenna_viesti("ratapiha", EHDOKKAAT)
    for tunniste in EHDOKKAAT["id"]:
        assert f'id="{tunniste}"' in viesti
    assert "ratapiha" in viesti
    assert "Laajuus: ei tiedossa" in viesti  # puuttuvaa ei korvata keksityllä


def test_kelvollinen_vastaus_hyvaksytaan():
    tarkista_vastaus(vastaus("P001", "P002", "P003"), list(EHDOKKAAT["id"]))


def test_keksitty_projekti_jaa_kiinni():
    with pytest.raises(ValueError, match="ei annettu"):
        tarkista_vastaus(vastaus("P001", "P002", "P999"), list(EHDOKKAAT["id"]))


def test_vaara_maara_valintoja_jaa_kiinni():
    with pytest.raises(ValueError, match="odotettiin"):
        tarkista_vastaus(vastaus("P001", "P002"), list(EHDOKKAAT["id"]))


def test_sama_projekti_kahdesti_jaa_kiinni():
    with pytest.raises(ValueError, match="useasti"):
        tarkista_vastaus(vastaus("P001", "P001", "P002"), list(EHDOKKAAT["id"]))


def test_agentti_palauttaa_valinnat_nimineen():
    agentti = Agentti(haku=ValeHaku(), llm=vale_llm(vastaus("P003", "P001", "P005")))
    tulos = agentti.suosittele("ratapiha")

    assert len(tulos["valinnat"]) == VALITTAVIA
    assert [v["id"] for v in tulos["valinnat"]] == ["P003", "P001", "P005"]
    assert tulos["valinnat"][0]["nimi"] == "Projekti 3"  # nimi omasta datasta
    assert tulos["referenssikappale"]
