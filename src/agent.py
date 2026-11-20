"""
Referenssiagentti: haku + kielimalli.

Kulku:
1. Haku (src/search.py) löytää 5 sisällöltään lähintä projektia.
2. Kielimalli saa tarjouspyynnön ja VAIN nämä 5 ehdokasta.
3. Malli valitsee 3 parasta, perustelee valinnat ja kirjoittaa
   tarjoukseen referenssikappaleen.
4. Koodi tarkistaa vastauksen: valittujen id:iden on oltava ehdokkaiden
   joukossa. Näin malli ei pääse "keksimään" projekteja.

Kielimallin valinta tehdään .env-tiedostossa:
    LLM_PROVIDER=anthropic   tai   LLM_PROVIDER=azure

Ajo komentoriviltä (projektin juuresta):
    python -m src.agent "ratapihan peruskorjaus, projektinjohto, 2026"
"""

import json
import os
import sys

from dotenv import load_dotenv

# Montako ehdokasta haku antaa ja montako malli valitsee.
EHDOKKAITA = 5
VALITTAVIA = 3

# Ohje mallille. Säännöt on kirjoitettu auki, koska malli noudattaa
# täsmällisiä ohjeita paremmin kuin yleisiä ("ole tarkka").
JARJESTELMAOHJE = f"""\
Olet suomalaisen rakennuttamis- ja konsulttiyrityksen tarjousasiantuntija.
Tehtäväsi on valita tarjoukseen sopivimmat referenssiprojektit.

Saat tarjouspyynnön kuvauksen ja {EHDOKKAITA} ehdokasprojektia <projekti>-tageissa.

Säännöt:
1. Valitse tasan {VALITTAVIA} projektia ehdokkaiden joukosta. Käytä niiden
   id-tunnisteita täsmälleen sellaisina kuin ne on annettu.
2. Käytä VAIN ehdokkaissa annettua tietoa. Älä keksi projekteja, lukuja,
   vuosia, kaupunkeja tai tehtäviä. Jos tieto puuttuu tai on "ei tiedossa",
   jätä se mainitsematta.
3. Perustele jokainen valinta 1–2 lauseella: mikä projektissa vastaa
   tarjouspyyntöä (toimiala, työn luonne, rooli, olosuhteet).
4. Kirjoita lopuksi referenssikappale (4–6 lausetta), jonka voi liittää
   tarjoukseen sellaisenaan. Kirjoita asiallista suomea me-muodossa
   ("Olemme toteuttaneet..."). Mainitse vain valitsemasi kolme projektia.
"""

# Vastauksen rakenne JSON-skeemana. Sama skeema toimii kummallakin
# palveluntarjoajalla, ja se pakottaa mallin vastaamaan koneluettavasti.
VASTAUKSEN_SKEEMA = {
    "type": "object",
    "properties": {
        "valinnat": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "perustelu": {"type": "string"},
                },
                "required": ["id", "perustelu"],
                "additionalProperties": False,
            },
        },
        "referenssikappale": {"type": "string"},
    },
    "required": ["valinnat", "referenssikappale"],
    "additionalProperties": False,
}


def muotoile_ehdokkaat(ehdokkaat):
    """Muuttaa ehdokasprojektit tekstiksi mallille.

    XML-tyyliset tagit erottavat projektit selvästi toisistaan, joten malli
    ei sekoita yhden projektin tietoja toiseen.
    """
    osat = []
    for _, p in ehdokkaat.iterrows():
        laajuus = (
            "ei tiedossa" if str(p["laajuus_meur"]) == "nan"
            else f"{p['laajuus_meur']} M€"
        )
        osat.append(
            f'<projekti id="{p["id"]}">\n'
            f"Nimi: {p['nimi']}\n"
            f"Toimiala: {p['toimiala']}\n"
            f"Vuosi: {p['vuosi']}\n"
            f"Kaupunki: {p['kaupunki']}\n"
            f"Laajuus: {laajuus}\n"
            f"Rooli: {p['rooli']}\n"
            f"Kuvaus: {p['kuvaus']}\n"
            f"</projekti>"
        )
    return "\n\n".join(osat)


def rakenna_viesti(tarjouspyynto, ehdokkaat):
    """Käyttäjäviesti: ehdokkaat ensin, tarjouspyyntö ja tehtävä lopuksi."""
    return (
        f"<ehdokkaat>\n{muotoile_ehdokkaat(ehdokkaat)}\n</ehdokkaat>\n\n"
        f"<tarjouspyynto>\n{tarjouspyynto}\n</tarjouspyynto>\n\n"
        f"Valitse {VALITTAVIA} sopivinta referenssiä ja kirjoita referenssikappale."
    )


def tarkista_vastaus(vastaus, sallitut_idt):
    """Varmistaa, ettei malli keksinyt projekteja. Nostaa ValueErrorin, jos:
    - valintoja ei ole tasan VALITTAVIA kappaletta
    - sama projekti on valittu kahdesti
    - valittu id ei ole ehdokkaiden joukossa (= keksitty projekti)
    """
    idt = [v["id"] for v in vastaus["valinnat"]]
    if len(idt) != VALITTAVIA:
        raise ValueError(f"Malli valitsi {len(idt)} projektia, odotettiin {VALITTAVIA}.")
    if len(set(idt)) != len(idt):
        raise ValueError(f"Malli valitsi saman projektin useasti: {idt}")
    keksityt = set(idt) - set(sallitut_idt)
    if keksityt:
        raise ValueError(f"Malli palautti projekteja, joita ei annettu: {keksityt}")
    if not vastaus["referenssikappale"].strip():
        raise ValueError("Referenssikappale on tyhjä.")


# --- Kielimallikutsut ------------------------------------------------------
# Kumpikin funktio ottaa saman syötteen ja palauttaa JSON-tekstin, joten
# muu koodi ei tiedä eikä välitä, kumpaa palvelua käytetään.


def kutsu_anthropic(jarjestelmaohje, viesti):
    """Anthropic Claude. Avain luetaan ympäristömuuttujasta ANTHROPIC_API_KEY."""
    import anthropic

    client = anthropic.Anthropic()
    vastaus = client.beta.messages.create(
        model=os.getenv("ANTHROPIC_MODEL") or "claude-opus-5-5",
        max_tokens=16000,
        system=jarjestelmaohje,
        messages=[{"role": "user", "content": viesti}],
        output_config={
            "effort": "medium",  # tehtävä on rajattu, ei tarvita syvintä päättelyä
            "format": {"type": "json_schema", "schema": VASTAUKSEN_SKEEMA},
        },
        # Jos mallin turvasuodatin hylkää pyynnön, palvelin yrittää
        # automaattisesti varamallilla samassa kutsussa.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if vastaus.stop_reason == "refusal":
        raise RuntimeError("Malli kieltäytyi vastaamasta.")
    if vastaus.stop_reason == "max_tokens":
        raise RuntimeError("Vastaus katkesi (max_tokens täyttyi).")
    return next(b.text for b in vastaus.content if b.type == "text")


def kutsu_azure(jarjestelmaohje, viesti):
    """Azure OpenAI. Asetukset luetaan AZURE_OPENAI_*-ympäristömuuttujista."""
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_version=os.environ["AZURE_OPENAI_API_VERSION"],
    )
    vastaus = client.chat.completions.create(
        model=os.environ["AZURE_OPENAI_DEPLOYMENT"],  # Azuressa: deploymentin nimi
        messages=[
            {"role": "system", "content": jarjestelmaohje},
            {"role": "user", "content": viesti},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "referenssit", "schema": VASTAUKSEN_SKEEMA, "strict": True},
        },
    )
    return vastaus.choices[0].message.content


PALVELUT = {"anthropic": kutsu_anthropic, "azure": kutsu_azure}
VAADITUT_AVAIMET = {
    "anthropic": ["ANTHROPIC_API_KEY"],
    "azure": [
        "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT",
        "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION",
    ],
}


def valitse_palvelu():
    """Lukee .env-tiedoston ja palauttaa valitun palvelun kutsufunktion."""
    load_dotenv()
    nimi = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
    if nimi not in PALVELUT:
        raise ValueError(f"LLM_PROVIDER='{nimi}' ei kelpaa. Vaihtoehdot: {list(PALVELUT)}")
    puuttuvat = [k for k in VAADITUT_AVAIMET[nimi] if not os.getenv(k)]
    if puuttuvat:
        raise RuntimeError(f"Täytä .env-tiedostoon: {', '.join(puuttuvat)}")
    return PALVELUT[nimi]


class Agentti:
    """Yhdistää haun ja kielimallin.

    Haku ja kielimalli annetaan parametreina (ns. riippuvuuksien injektointi).
    Testeissä niiden tilalle voi antaa valeversiot, jolloin testit eivät
    tarvitse API-avainta eivätkä maksa mitään.
    """

    def __init__(self, haku=None, llm=None):
        if haku is None:
            from src.search import Haku
            haku = Haku()
        self.haku = haku
        self.llm = llm or valitse_palvelu()

    def suosittele(self, tarjouspyynto):
        ehdokkaat = self.haku.hae(tarjouspyynto, k=EHDOKKAITA)
        viesti = rakenna_viesti(tarjouspyynto, ehdokkaat)

        vastaus = json.loads(self.llm(JARJESTELMAOHJE, viesti))
        tarkista_vastaus(vastaus, list(ehdokkaat["id"]))

        # Liitetään valintoihin projektin nimi omasta datasta (ei mallilta),
        # jotta näytettävä nimi on varmasti oikein.
        nimet = dict(zip(ehdokkaat["id"], ehdokkaat["nimi"]))
        for v in vastaus["valinnat"]:
            v["nimi"] = nimet[v["id"]]

        return {
            "ehdokkaat": ehdokkaat,
            "valinnat": vastaus["valinnat"],
            "referenssikappale": vastaus["referenssikappale"],
        }


def main():
    tarjouspyynto = " ".join(sys.argv[1:]) or "ratapihan peruskorjaus, projektinjohto, 2026"
    try:
        agentti = Agentti()
    except (RuntimeError, ValueError) as virhe:
        sys.exit(f"Asetusvirhe: {virhe}")

    tulos = agentti.suosittele(tarjouspyynto)

    print(f'\nTarjouspyyntö: "{tarjouspyynto}"\n')
    print("Haun ehdokkaat:", ", ".join(tulos["ehdokkaat"]["id"]))
    print("\nValitut referenssit:")
    for i, v in enumerate(tulos["valinnat"], 1):
        print(f"  {i}. {v['id']} {v['nimi']}\n     {v['perustelu']}")
    print(f"\nReferenssikappale:\n{tulos['referenssikappale']}")


if __name__ == "__main__":
    main()
