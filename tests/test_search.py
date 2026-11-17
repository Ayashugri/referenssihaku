"""
Yksikkötestit hakufunktioille.

Ajo projektin juuresta:
    python -m pytest tests/test_search.py -v

Matematiikkaa testataan pienillä käsin tehdyillä vektoreilla, joiden oikea
vastaus tiedetään etukäteen. Haku-luokkaa testataan valemallilla, joten
testit eivät tarvitse oikeaa kielimallia ja ne ovat nopeita.
"""

import numpy as np
import pandas as pd

from src import search
from src.search import Haku, kosinisamankaltaisuus, normalisoi


def test_normalisoitu_vektori_on_pituudeltaan_yksi():
    v = normalisoi(np.array([3.0, 4.0]))  # pituus 5 -> (0.6, 0.8)
    assert np.isclose(np.linalg.norm(v), 1.0)


def test_kosini_tunnetuilla_vektoreilla():
    kysely = np.array([1.0, 0.0])
    vektorit = np.array([
        [2.0, 0.0],   # sama suunta (pituudella ei väliä) -> 1
        [0.0, 5.0],   # kohtisuorassa -> 0
        [-1.0, 0.0],  # vastakkainen -> -1
    ])
    assert np.allclose(kosinisamankaltaisuus(kysely, vektorit), [1.0, 0.0, -1.0])


class ValeMalli:
    """Korvaa oikean mallin: sana 'rata' -> [1, 0], muut -> [0, 1]."""

    def encode(self, tekstit):
        if isinstance(tekstit, str):
            return np.array([1.0, 0.0]) if "rata" in tekstit else np.array([0.0, 1.0])
        return np.array([self.encode(t) for t in tekstit])


def test_haku_palauttaa_lahimmat_jarjestyksessa(tmp_path, monkeypatch):
    # Ohjataan välimuisti väliaikaiseen kansioon, ettei oikeaa tiedostoa kosketa.
    monkeypatch.setattr(search, "VEKTORIT", tmp_path / "vektorit.npz")
    csv = tmp_path / "data.csv"
    pd.DataFrame([
        {"id": "A", "nimi": "Koulu", "toimiala": "koulu", "rooli": "x", "kuvaus": "koulu", "vuosi": 2020},
        {"id": "B", "nimi": "Ratapiha", "toimiala": "raide", "rooli": "x", "kuvaus": "rata", "vuosi": 2021},
    ]).to_csv(csv, index=False)

    tulos = Haku(csv, malli=ValeMalli()).hae("ratapihan korjaus", k=2)

    assert list(tulos["id"]) == ["B", "A"]           # paras ensin
    assert tulos.loc[0, "samankaltaisuus"] == 1.0
