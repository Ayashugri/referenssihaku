"""
Streamlit-käyttöliittymä referenssihaulle.

Käynnistys projektin juuresta:
    streamlit run app.py

Sovellus avautuu selaimeen osoitteeseen http://localhost:8501.

Toiminta:
1. Käyttäjä kirjoittaa tarjouspyynnön kuvauksen.
2. Haku näyttää 5 lähintä projektia (toimii aina, ei vaadi API-avainta).
3. Jos .env-tiedostossa on API-avain, kielimalli valitsee 3 parasta,
   perustelee ne ja kirjoittaa referenssikappaleen.

Streamlit ajaa tämän tiedoston ylhäältä alas AINA, kun käyttäjä tekee jotain
(painaa nappia, kirjoittaa). Siksi raskaat asiat, kuten mallin lataus,
tallennetaan välimuistiin, jotta niitä ei tehdä joka kerta uudelleen.
"""

import streamlit as st

from src.agent import Agentti
from src.search import Haku

ESIMERKIT = [
    "ratapihan peruskorjaus, projektinjohto, 2026",
    "koulun sisäilmaongelmien korjaus",
    "sairaalan laajennus niin, että hoitotyö jatkuu rakentamisen aikana",
    "kaukolämmön tuotanto ja lämmön varastointi",
]

st.set_page_config(page_title="Referenssihaku", page_icon="🏗️", layout="wide")


# --- Raskaat resurssit välimuistiin -----------------------------------------
# @st.cache_resource: funktio ajetaan vain kerran, ja sama tulos (haku ja sen
# malli) käytetään kaikissa myöhemmissä ajoissa. Ilman tätä malli ladattaisiin
# uudelleen jokaisella napin painalluksella.


@st.cache_resource(show_spinner="Ladataan hakumallia...")
def lataa_haku():
    return Haku()


@st.cache_resource
def lataa_agentti(_haku):
    """Palauttaa (agentti, None) tai (None, virheviesti), jos avain puuttuu.

    Alaviiva _haku-parametrin edessä kertoo Streamlitille, ettei sitä
    tarvitse käyttää välimuistin avaimena.
    """
    try:
        return Agentti(haku=_haku), None
    except (RuntimeError, ValueError) as virhe:
        return None, str(virhe)


# --- Sivun yläosa -----------------------------------------------------------

st.title("🏗️ Referenssihaku")
st.caption(
    "Kirjoita tarjouspyynnön kuvaus, niin työkalu etsii aiemmista projekteista "
    "sopivimmat referenssit. **Data on kuvitteellista esimerkkidataa.**"
)

try:
    haku = lataa_haku()
except FileNotFoundError:
    st.error("Siivottu data puuttuu. Aja ensin terminaalissa: `python -m src.clean`")
    st.stop()  # lopettaa sivun piirtämisen tähän

agentti, agentin_virhe = lataa_agentti(haku)

# --- Sivupalkki: esimerkit ja tila -------------------------------------------

with st.sidebar:
    st.subheader("Esimerkkikyselyt")
    for esimerkki in ESIMERKIT:
        # Napin painallus tallentaa esimerkin tekstikenttään (session_state
        # säilyttää arvot Streamlitin uudelleenajojen välillä).
        if st.button(esimerkki, width="stretch"):
            st.session_state["kysely"] = esimerkki

    st.divider()
    st.subheader("Tila")
    st.write(f"Projekteja: **{len(haku.df)}**")
    if agentti:
        st.success("Kielimalli käytössä")
    else:
        st.warning("Kielimalli ei käytössä: vain haku toimii.")
        st.caption(agentin_virhe)

# --- Haku --------------------------------------------------------------------

kysely = st.text_input(
    "Tarjouspyynnön kuvaus",
    key="kysely",
    placeholder="esim. ratapihan peruskorjaus, projektinjohto, 2026",
)

if not kysely.strip():
    st.info("Kirjoita kuvaus yllä olevaan kenttään tai valitse esimerkki sivupalkista.")
    st.stop()

ehdokkaat = haku.hae(kysely, k=5)

st.subheader("1. Haun 5 lähintä projektia")
st.caption("Järjestetty kosinisamankaltaisuuden mukaan (suurempi = lähempänä kyselyä).")
st.dataframe(
    ehdokkaat[["samankaltaisuus", "id", "nimi", "toimiala", "rooli", "vuosi", "kaupunki"]],
    hide_index=True,
    width="stretch",
)
with st.expander("Näytä projektien kuvaukset"):
    for _, p in ehdokkaat.iterrows():
        st.markdown(f"**{p['id']} {p['nimi']}**: {p['kuvaus']}")

# --- Kielimalli ----------------------------------------------------------------

st.subheader("2. Referenssit ja tarjousteksti")

if not agentti:
    st.info(
        "Tämä osa vaatii API-avaimen. Lisää avain `.env`-tiedostoon "
        "ja käynnistä sovellus uudelleen."
    )
    st.stop()

# Kielimallikutsu maksaa, joten se tehdään vasta napin painalluksesta,
# ei automaattisesti jokaisella näppäilyllä.
if st.button("Valitse 3 parasta ja kirjoita referenssikappale", type="primary"):
    with st.spinner("Kielimalli valitsee ja kirjoittaa..."):
        try:
            tulos = agentti.suosittele(kysely)
        except Exception as virhe:
            st.error(f"Kielimallikutsu epäonnistui: {virhe}")
            st.stop()

    for i, v in enumerate(tulos["valinnat"], 1):
        st.markdown(f"**{i}. {v['id']} {v['nimi']}**  \n{v['perustelu']}")

    st.markdown("**Referenssikappale tarjoukseen:**")
    st.text_area("Kopioitava teksti", tulos["referenssikappale"], height=180)
    st.caption("Tarkista teksti aina ennen tarjoukseen liittämistä.")
