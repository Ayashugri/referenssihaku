"""
Semanttinen haku: löytää kyselyä sisällöltään lähimmät projektit.

Idea lyhyesti:
1. Jokainen projekti muutetaan tekstistä vektoriksi (embedding), eli
   384 luvun listaksi, joka kuvaa tekstin merkitystä.
2. Myös käyttäjän kysely muutetaan samanlaiseksi vektoriksi.
3. Lasketaan kosinisamankaltaisuus kyselyn ja jokaisen projektin välillä.
   Mitä lähempänä arvo on lukua 1, sitä samankaltaisempi merkitys.
4. Palautetaan k parasta.

Ajo komentoriviltä (projektin juuresta):
    python -m src.search "ratapihan peruskorjaus, projektinjohto, 2026"
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJEKTIN_JUURI = Path(__file__).resolve().parent.parent
SIIVOTTU = PROJEKTIN_JUURI / "data" / "projektit_clean.csv"
VEKTORIT = PROJEKTIN_JUURI / "data" / "embeddings.npz"

# Monikielinen malli, joka on koulutettu nimenomaan hakuun (kysymys -> vastaus).
# Pieni (~450 Mt) ja ajetaan paikallisesti, joten API-avainta ei tarvita eikä
# data lähde koneelta.
MALLI = "intfloat/multilingual-e5-small"

# Ensimmäinen kokeiltu malli (lähtötaso). Se on yleiskäyttöinen eikä
# hakuun koulutettu: ratapihakyselyssä paras osuma P001 jäi sijalle 33.
LAHTOTASON_MALLI = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def etuliitteet(malli_nimi):
    """E5-mallit on koulutettu etuliitteillä: 'query: ' kyselyille ja
    'passage: ' haettaville teksteille. Ilman niitä tulokset heikkenevät.
    Muut mallit eivät käytä etuliitteitä."""
    if "e5" in malli_nimi:
        return "query: ", "passage: "
    return "", ""


def projektin_teksti(rivi):
    """Yhdistää projektin tärkeimmät kentät yhdeksi hakutekstiksi.

    Pelkkä kuvaus ei riitä: nimi ja rooli sisältävät usein juuri ne sanat,
    joilla tarjouspyynnössä haetaan (esim. 'peruskorjaus', 'projektinjohto').
    """
    return (
        f"{rivi['nimi']}. Toimiala: {rivi['toimiala']}. "
        f"Rooli: {rivi['rooli']}. {rivi['kuvaus']}"
    )


def normalisoi(vektorit):
    """Skaalaa jokaisen vektorin pituudeksi 1 (rivi kerrallaan)."""
    pituudet = np.linalg.norm(vektorit, axis=-1, keepdims=True)
    return vektorit / np.clip(pituudet, 1e-12, None)  # ei jakoa nollalla


def kosinisamankaltaisuus(kysely, vektorit):
    """Kosinisamankaltaisuus kyselyvektorin ja jokaisen projektivektorin välillä.

    Kaava: cos(a, b) = (a · b) / (|a| * |b|)
    Kun vektorit normalisoidaan ensin pituuteen 1, nimittäjä on 1, ja jäljelle
    jää pelkkä pistetulo. Matriisikertolasku laskee sen kaikille kerralla.

    Tulos on välillä -1...1: 1 = sama suunta (sama merkitys), 0 = ei yhteyttä.
    """
    return normalisoi(vektorit) @ normalisoi(kysely)


def lataa_malli(malli_nimi):
    """Ladataan malli vasta tarvittaessa (tuonti ja lataus kestävät hetken)."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(malli_nimi)


class Haku:
    """Pitää datan, mallin ja vektorit muistissa, jotta jokainen kysely on nopea."""

    def __init__(self, data_polku=SIIVOTTU, malli=None, malli_nimi=MALLI):
        if not Path(data_polku).exists():
            raise FileNotFoundError(
                f"{data_polku} puuttuu. Aja ensin: python -m src.clean"
            )
        self.df = pd.read_csv(data_polku)
        self.malli_nimi = malli_nimi
        self.kysely_etuliite, self.teksti_etuliite = etuliitteet(malli_nimi)
        self.malli = malli or lataa_malli(malli_nimi)
        self.vektorit = self._lataa_tai_laske_vektorit()

    def _lataa_tai_laske_vektorit(self):
        """Käytetään tallennettuja vektoreita, jos ne vastaavat nykyistä dataa.

        Vektoreiden laskeminen on hidasta, joten ne tallennetaan tiedostoon.
        Ne lasketaan uudelleen, jos data tai malli on vaihtunut.
        """
        tekstit = [
            self.teksti_etuliite + projektin_teksti(r) for _, r in self.df.iterrows()
        ]
        if VEKTORIT.exists():
            tallennettu = np.load(VEKTORIT, allow_pickle=False)
            if (
                str(tallennettu["malli"]) == self.malli_nimi
                and list(tallennettu["tekstit"]) == tekstit
            ):
                return tallennettu["vektorit"]

        print(f"Lasketaan vektorit {len(tekstit)} projektille...", file=sys.stderr)
        vektorit = self.malli.encode(tekstit)
        np.savez(
            VEKTORIT, vektorit=vektorit, tekstit=np.array(tekstit), malli=self.malli_nimi
        )
        return vektorit

    def hae(self, kysely, k=5):
        """Palauttaa k samankaltaisinta projektia DataFramena, paras ensin."""
        kyselyvektori = self.malli.encode(self.kysely_etuliite + kysely)
        pisteet = kosinisamankaltaisuus(kyselyvektori, self.vektorit)
        # argsort järjestää pienimmästä suurimpaan, [::-1] kääntää järjestyksen
        parhaat = np.argsort(pisteet)[::-1][:k]
        tulos = self.df.iloc[parhaat].copy()
        tulos.insert(0, "samankaltaisuus", pisteet[parhaat].round(3))
        return tulos.reset_index(drop=True)


def main():
    kysely = " ".join(sys.argv[1:]) or "ratapihan peruskorjaus, projektinjohto, 2026"
    haku = Haku()
    tulos = haku.hae(kysely, k=5)

    print(f'\nKysely: "{kysely}"\n')
    sarakkeet = ["samankaltaisuus", "id", "nimi", "toimiala", "rooli", "vuosi"]
    print(tulos[sarakkeet].to_string(index=False))


if __name__ == "__main__":
    main()
