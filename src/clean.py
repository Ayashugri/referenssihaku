"""
Datan siivous: lukee data/projektit.csv, korjaa virheet ja tallentaa
tuloksen tiedostoon data/projektit_clean.csv.

Ajo komentoriviltä (projektin juuresta):
    python -m src.clean

Jokainen korjausvaihe on oma funktionsa. Näin jokaisen vaiheen voi
testata erikseen (tests/test_clean.py) ja selittää yksi kerrallaan.
Funktiot palauttavat uuden DataFramen ja listan raporttiriveistä.
"""

import re
from pathlib import Path

import pandas as pd

# Polut lasketaan tämän tiedoston sijainnista, joten skripti toimii
# riippumatta siitä, mistä kansiosta se käynnistetään.
PROJEKTIN_JUURI = Path(__file__).resolve().parent.parent
RAAKADATA = PROJEKTIN_JUURI / "data" / "projektit.csv"
SIIVOTTU = PROJEKTIN_JUURI / "data" / "projektit_clean.csv"

TEKSTISARAKKEET = ["id", "nimi", "toimiala", "kaupunki", "rooli", "kuvaus"]
SALLITUT_TOIMIALAT = {"raide", "silta", "koulu", "sairaala", "energia", "vesihuolto"}

# Korvaava arvo puuttuvalle tekstille. Ei arvata oikeaa arvoa,
# vaan kerrotaan rehellisesti, että tieto puuttuu.
EI_TIEDOSSA = "ei tiedossa"


# Rikkinäinen merkkipari: 'Ã' tai 'Â' + merkki väliltä U+0080–U+00BF.
# Esim. ä = UTF-8-tavut C3 A4, jotka Latin-1:nä näkyvät muodossa 'Ã¤'.
MOJIBAKE = re.compile("[ÃÂ][\u0080-¿]")


def _korjaa_pari(osuma):
    """Korjaa yhden merkkiparin: takaisin tavuiksi (Latin-1) ja oikein luettuna (UTF-8)."""
    try:
        return osuma.group().encode("latin-1").decode("utf-8")
    except UnicodeDecodeError:
        return osuma.group()  # ei ollut oikea virhe, jätetään ennalleen


def korjaa_merkisto(teksti):
    """Korjaa 'mojibaken', esim. 'SeinÃ¤joki' -> 'Seinäjoki'.

    Virhe syntyy, kun UTF-8-tekstiä luetaan Latin-1-koodauksella.
    Korjataan vain rikkinäiset merkkiparit eikä koko tekstiä, koska samassa
    tekstissä voi olla myös ehjiä ä/ö-kirjaimia (ks. testi
    test_sekateksti_korjautuu). Koko tekstin uudelleenkoodaus kaatuisi niihin.
    """
    if not isinstance(teksti, str):
        return teksti  # arvo puuttuu (NaN), ei korjattavaa
    return MOJIBAKE.sub(_korjaa_pari, teksti)


def korjaa_merkistovirheet(df):
    """Vaihe 1: rikkinäiset ä/ö-merkit kaikista tekstisarakkeista."""
    df = df.copy()  # ei muokata alkuperäistä DataFramea
    raportti = []
    for sarake in TEKSTISARAKKEET:
        korjattu = df[sarake].map(korjaa_merkisto)
        muuttuneet = df[sarake].notna() & (korjattu != df[sarake])
        for rivi in df[muuttuneet].index:
            raportti.append(
                f"Merkistö: {df.at[rivi, 'id']} sarake '{sarake}' korjattu"
            )
        df[sarake] = korjattu
    return df, raportti


def siisti_tekstit(df):
    """Vaihe 2: välilyönnit pois alusta ja lopusta, toimiala pieniksi kirjaimiksi."""
    df = df.copy()
    raportti = []
    alkuperainen = df["toimiala"].copy()  # talteen ennen muutoksia raporttia varten

    for sarake in TEKSTISARAKKEET:
        df[sarake] = df[sarake].str.strip()
    df["toimiala"] = df["toimiala"].str.lower()
    for rivi in df[alkuperainen != df["toimiala"]].index:
        raportti.append(
            f"Toimiala: {df.at[rivi, 'id']} '{alkuperainen[rivi]}' -> '{df.at[rivi, 'toimiala']}'"
        )
    return df, raportti


def korjaa_laajuus(df):
    """Vaihe 3: laajuus_meur numeroksi (desimaalipilkku -> piste)."""
    df = df.copy()
    raportti = []
    teksti = df["laajuus_meur"].astype("string")
    pilkulliset = teksti.str.contains(",", na=False)
    for rivi in df[pilkulliset].index:
        raportti.append(
            f"Laajuus: {df.at[rivi, 'id']} '{teksti[rivi]}' -> desimaalipilkku korjattu"
        )
    # errors="coerce": jos arvo ei silti ole numero, siitä tulee NaN
    # eikä koko ohjelma kaadu.
    df["laajuus_meur"] = pd.to_numeric(teksti.str.replace(",", "."), errors="coerce")
    return df, raportti


def poista_kaksoiskappaleet(df):
    """Vaihe 4: poistetaan rivit, joiden id on jo esiintynyt.

    Verrataan id:tä eikä koko riviä, jotta löydetään myös kaksoiskappaleet,
    joissa jokin muu sarake eroaa (esim. kirjoitusvirheen takia).
    Tämä tehdään vasta siivouksen jälkeen, jolloin vertailu on luotettavampi.
    """
    toistuvat = df["id"].duplicated(keep="first")
    raportti = [
        f"Kaksoiskappale: {tunniste} poistettu (pidettiin ensimmäinen)"
        for tunniste in df.loc[toistuvat, "id"]
    ]
    return df[~toistuvat].reset_index(drop=True), raportti


def kasittele_puuttuvat(df):
    """Vaihe 5: puuttuvat arvot.

    Periaate: rivi pidetään, jos haun kannalta tärkein tieto (kuvaus) on
    olemassa. Puuttuvaa tietoa EI keksitä.
    - kuvaus tai id puuttuu -> rivi poistetaan (sitä ei voi hakea)
    - kaupunki/rooli puuttuu -> merkitään "ei tiedossa"
    - laajuus puuttuu -> jätetään tyhjäksi (NaN), koska numeron
      arvaaminen vääristäisi tarjoukseen menevää tietoa
    """
    df = df.copy()
    raportti = []

    kelvoton = df["id"].isna() | df["kuvaus"].isna()
    for rivi in df[kelvoton].index:
        raportti.append(f"Puuttuva: rivi {rivi} poistettu (ei id:tä tai kuvausta)")
    df = df[~kelvoton]

    for sarake in ["kaupunki", "rooli"]:
        for tunniste in df.loc[df[sarake].isna(), "id"]:
            raportti.append(f"Puuttuva: {tunniste} '{sarake}' -> '{EI_TIEDOSSA}'")
        df[sarake] = df[sarake].fillna(EI_TIEDOSSA)

    for tunniste in df.loc[df["laajuus_meur"].isna(), "id"]:
        raportti.append(f"Puuttuva: {tunniste} 'laajuus_meur' jätetty tyhjäksi")

    return df.reset_index(drop=True), raportti


def tarkista(df):
    """Lopputarkistus: palauttaa listan ongelmista (tyhjä lista = kaikki kunnossa)."""
    ongelmat = []
    tuntemattomat = set(df["toimiala"]) - SALLITUT_TOIMIALAT
    if tuntemattomat:
        ongelmat.append(f"Tuntemattomat toimialat: {tuntemattomat}")
    if df["id"].duplicated().any():
        ongelmat.append("id:issä on yhä kaksoiskappaleita")
    if not pd.api.types.is_numeric_dtype(df["laajuus_meur"]):
        ongelmat.append("laajuus_meur ei ole numeerinen")
    if df[TEKSTISARAKKEET].apply(lambda s: s.str.contains("Ã", na=False)).any().any():
        ongelmat.append("Rikkinäisiä merkkejä on yhä jäljellä")
    return ongelmat


def siivoa(df):
    """Ajaa kaikki vaiheet järjestyksessä ja kokoaa yhteisen raportin."""
    raportti = []
    for vaihe in [
        korjaa_merkistovirheet,  # ensin merkistö, jotta strip/lower toimivat oikein
        siisti_tekstit,
        korjaa_laajuus,
        poista_kaksoiskappaleet,  # vasta siistimisen jälkeen
        kasittele_puuttuvat,
    ]:
        df, vaiheen_raportti = vaihe(df)
        raportti.extend(vaiheen_raportti)
    return df, raportti


def main():
    # dtype=str: luetaan kaikki ensin tekstinä, jotta pandas ei arvaa
    # tyyppejä väärin. Numerot muunnetaan itse hallitusti.
    raaka = pd.read_csv(RAAKADATA, dtype=str, encoding="utf-8")
    siivottu, raportti = siivoa(raaka)
    siivottu["vuosi"] = siivottu["vuosi"].astype(int)

    print(f"Luettu:    {len(raaka)} riviä ({RAAKADATA.name})")
    print(f"Siivottu:  {len(siivottu)} riviä\n")
    print(f"Korjaukset ({len(raportti)} kpl):")
    for rivi in raportti:
        print(f"  - {rivi}")

    ongelmat = tarkista(siivottu)
    print("\nLopputarkistus:", "OK" if not ongelmat else ongelmat)

    siivottu.to_csv(SIIVOTTU, index=False, encoding="utf-8")
    print(f"Tallennettu: {SIIVOTTU.relative_to(PROJEKTIN_JUURI)}")


if __name__ == "__main__":
    main()
