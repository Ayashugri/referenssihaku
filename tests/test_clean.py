"""
Yksikkötestit siivousfunktioille.

Ajo projektin juuresta:
    python -m pytest tests/test_clean.py -v

Jokainen testi rakentaa pienen esimerkkitaulukon, ajaa yhden funktion
ja tarkistaa tuloksen. Testit eivät riipu oikeasta CSV-tiedostosta.
"""

import pandas as pd

from src.clean import (
    korjaa_laajuus,
    korjaa_merkisto,
    kasittele_puuttuvat,
    poista_kaksoiskappaleet,
    siisti_tekstit,
    siivoa,
    tarkista,
)


def esimerkki(**muutokset):
    """Yksi kunnollinen rivi, jota testit voivat muokata."""
    rivi = {
        "id": "P001", "nimi": "Testi", "toimiala": "raide", "vuosi": "2020",
        "kaupunki": "Oulu", "laajuus_meur": "1.0", "rooli": "suunnittelu",
        "kuvaus": "Kuvaus.",
    }
    rivi.update(muutokset)
    return rivi


def test_merkisto_korjautuu():
    assert korjaa_merkisto("SeinÃ¤joki") == "Seinäjoki"
    assert korjaa_merkisto("LÃ¤mpÃ¶pumppu") == "Lämpöpumppu"


def test_sekateksti_korjautuu():
    # Ehjä ö ja rikkinäinen ä samassa tekstissä (kuten rivillä P027).
    # Tämä testi lisättiin, koska ensimmäinen versio ei korjannut tätä.
    assert korjaa_merkisto("pölyä kÃ¤ytÃ¶ssÃ¤") == "pölyä käytössä"


def test_ehja_teksti_ei_muutu():
    assert korjaa_merkisto("Seinäjoki") == "Seinäjoki"
    assert korjaa_merkisto(None) is None


def test_toimiala_yhtenaistetaan():
    df = pd.DataFrame([esimerkki(toimiala="Silta "), esimerkki(id="P002", toimiala="ENERGIA")])
    tulos, raportti = siisti_tekstit(df)
    assert list(tulos["toimiala"]) == ["silta", "energia"]
    assert len(raportti) == 2


def test_desimaalipilkku_muuttuu_numeroksi():
    df = pd.DataFrame([esimerkki(laajuus_meur="17,0")])
    tulos, _ = korjaa_laajuus(df)
    assert tulos.loc[0, "laajuus_meur"] == 17.0


def test_kaksoiskappale_poistetaan():
    df = pd.DataFrame([esimerkki(), esimerkki()])
    tulos, raportti = poista_kaksoiskappaleet(df)
    assert len(tulos) == 1
    assert len(raportti) == 1


def test_puuttuvaa_laajuutta_ei_keksita():
    df = pd.DataFrame([esimerkki(laajuus_meur=None, rooli=None)])
    df["laajuus_meur"] = pd.to_numeric(df["laajuus_meur"])
    tulos, _ = kasittele_puuttuvat(df)
    assert pd.isna(tulos.loc[0, "laajuus_meur"])   # jää tyhjäksi
    assert tulos.loc[0, "rooli"] == "ei tiedossa"  # merkitään rehellisesti


def test_rivi_ilman_kuvausta_poistetaan():
    df = pd.DataFrame([esimerkki(), esimerkki(id="P002", kuvaus=None)])
    df["laajuus_meur"] = pd.to_numeric(df["laajuus_meur"])
    tulos, _ = kasittele_puuttuvat(df)
    assert list(tulos["id"]) == ["P001"]


def test_koko_putki_tuottaa_puhtaan_datan():
    df = pd.DataFrame([
        esimerkki(kaupunki="SeinÃ¤joki", toimiala="Silta ", laajuus_meur="17,0"),
        esimerkki(kaupunki="SeinÃ¤joki", toimiala="Silta ", laajuus_meur="17,0"),
    ])
    tulos, _ = siivoa(df)
    assert len(tulos) == 1
    assert tarkista(tulos) == []
