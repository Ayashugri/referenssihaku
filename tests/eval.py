"""
Arviointi: kuinka hyvin haku ja agentti löytävät oikeat referenssit?

Ajo projektin juuresta:
    python -m tests.eval          # vain haku (ilmainen, ei API-avainta)
    python -m tests.eval --llm    # myös haku + LLM (vaatii avaimen, maksaa)

Menetelmä:
- TESTIKYSELYT sisältää 10 tarjouspyyntöä ja jokaiselle ne projektit,
  jotka ovat "oikeita vastauksia". Ne on päätetty ETUKÄTEEN datan perusteella,
  ei katsomalla, mitä haku palauttaa (muuten testi olisi jäävi).
- Kyselyt on muotoiltu eri sanoin kuin projektien kuvaukset, jotta testataan
  merkityksen ymmärtämistä eikä pelkkää sanojen täsmäämistä.

Mittarit:
- recall@5: kuinka suuri osa oikeista projekteista on haun 5 ehdokkaan joukossa.
  Tämä mittaa hakua: LLM ei voi valita projektia, jota haku ei antanut.
- osumat@3: kuinka moni käyttäjälle näytetyistä kolmesta on oikea. Verrataan:
    a) pelkkä haku: haun 3 parasta
    b) haku + LLM: mallin valitsemat 3 (viidestä ehdokkaasta)
  Jaetaan luvulla min(3, oikeiden määrä), jotta 1.0 on aina saavutettavissa.
"""

import argparse

import pandas as pd
from tabulate import tabulate

from src.search import LAHTOTASON_MALLI, MALLI, Haku

# (tarjouspyyntö, oikeat projektit)
TESTIKYSELYT = [
    ("ratapihan peruskorjaus liikenteen aikana, projektinjohto", {"P001", "P007", "P002", "P050"}),
    ("koulun sisäilmaongelmien korjaus", {"P021", "P019", "P023"}),
    ("sairaalan laajennus niin, että hoitotyö jatkuu rakentamisen aikana", {"P026", "P033", "P027", "P029"}),
    ("uusi silta vesistön yli", {"P010", "P014", "P011", "P016"}),
    ("kaukolämmön tuotanto ja lämmön varastointi", {"P034", "P038", "P036", "P041"}),
    ("jätevedenpuhdistus ja viemäröinti", {"P042", "P044", "P048"}),
    ("talousveden hankinta ja vedenottamo", {"P043", "P047", "P049", "P045"}),
    ("kustannusarvio julkiseen talonrakennushankkeeseen", {"P009", "P024", "P031"}),
    ("uusiutuva sähköntuotanto ja verkkoliityntä", {"P035", "P037", "P040"}),
    ("kaupunkiraideliikenne: raitiotie tai metro", {"P004", "P008"}),
]


def recall_at_k(loydetyt, oikeat, k):
    """Osuus oikeista, jotka ovat k ensimmäisen löydetyn joukossa (0.0–1.0)."""
    return len(set(loydetyt[:k]) & oikeat) / len(oikeat)


def osumat_at_3(valitut, oikeat):
    """Moniko kolmesta näytetystä on oikea, suhteessa parhaaseen mahdolliseen."""
    return len(set(valitut[:3]) & oikeat) / min(3, len(oikeat))


def arvioi_haku(haku):
    """Ajaa kaikki testikyselyt haulla. Palauttaa rivin per kysely."""
    rivit = []
    for kysely, oikeat in TESTIKYSELYT:
        loydetyt = list(haku.hae(kysely, k=5)["id"])
        rivit.append({
            "kysely": kysely,
            "ehdokkaat": loydetyt,
            "recall@5": recall_at_k(loydetyt, oikeat, 5),
            "osumat@3": osumat_at_3(loydetyt, oikeat),
        })
    return rivit


def arvioi_agentti(agentti):
    """Ajaa testikyselyt agentilla (haku + LLM). Jokainen kysely = yksi API-kutsu."""
    rivit = []
    for kysely, oikeat in TESTIKYSELYT:
        try:
            valitut = [v["id"] for v in agentti.suosittele(kysely)["valinnat"]]
            rivit.append({"kysely": kysely, "valitut": valitut,
                          "osumat@3": osumat_at_3(valitut, oikeat)})
        except Exception as virhe:  # yksi epäonnistuminen ei kaada koko ajoa
            print(f"  Virhe kyselyssä '{kysely}': {virhe}")
            rivit.append({"kysely": kysely, "valitut": [], "osumat@3": 0.0})
    return rivit


def keskiarvo(rivit, mittari):
    return sum(r[mittari] for r in rivit) / len(rivit)


def main():
    parser = argparse.ArgumentParser(description="Referenssihaun arviointi")
    parser.add_argument("--llm", action="store_true",
                        help="arvioi myös haku + LLM (vaatii API-avaimen ja maksaa)")
    args = parser.parse_args()

    # 1) Kaksi hakumallia rinnakkain: lähtötaso ja nykyinen.
    tulokset = {}
    for nimi in [LAHTOTASON_MALLI, MALLI]:
        print(f"Arvioidaan haku: {nimi}")
        tulokset[nimi] = arvioi_haku(Haku(malli_nimi=nimi))

    # 2) Kyselykohtainen taulukko nykyiselle mallille, jotta virheet näkyvät.
    nykyinen = tulokset[MALLI]
    print(f"\nKyselykohtaiset tulokset ({MALLI}):\n")
    print(tabulate(
        [[r["kysely"][:45], ", ".join(r["ehdokkaat"]), f"{r['recall@5']:.2f}", f"{r['osumat@3']:.2f}"]
         for r in nykyinen],
        headers=["Kysely", "Haun 5 ehdokasta", "recall@5", "osumat@3"],
    ))

    # 3) Yhteenveto.
    yhteenveto = [
        [f"Haku ({nimi.split('/')[-1]})", f"{keskiarvo(r, 'recall@5'):.2f}", f"{keskiarvo(r, 'osumat@3'):.2f}"]
        for nimi, r in tulokset.items()
    ]

    if args.llm:
        from src.agent import Agentti
        print("\nArvioidaan haku + LLM (10 API-kutsua)...")
        agentti_rivit = arvioi_agentti(Agentti(haku=Haku(malli_nimi=MALLI)))
        # LLM valitsee haun ehdokkaista, joten recall@5 on sama kuin haulla.
        yhteenveto.append([
            "Haku + LLM", f"{keskiarvo(nykyinen, 'recall@5'):.2f}",
            f"{keskiarvo(agentti_rivit, 'osumat@3'):.2f}",
        ])
        print(tabulate(
            [[r["kysely"][:45], ", ".join(r["valitut"]), f"{r['osumat@3']:.2f}"] for r in agentti_rivit],
            headers=["Kysely", "LLM:n valinnat", "osumat@3"],
        ))
    else:
        yhteenveto.append(["Haku + LLM", "–", "ei ajettu (käytä --llm)"])

    print(f"\nYhteenveto ({len(TESTIKYSELYT)} kyselyä, keskiarvot):\n")
    print(tabulate(yhteenveto, headers=["Menetelmä", "recall@5", "osumat@3"]))


if __name__ == "__main__":
    main()
