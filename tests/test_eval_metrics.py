"""
Mittareiden yksikkötestit: tarkistetaan laskukaavat käsin lasketuilla esimerkeillä.

Ajo projektin juuresta:
    python -m pytest tests/test_eval_metrics.py -v
"""

from tests.eval import TESTIKYSELYT, osumat_at_3, recall_at_k


def test_recall_kaikki_loytyivat():
    assert recall_at_k(["A", "B", "C", "D", "E"], {"A", "C"}, 5) == 1.0


def test_recall_puolet_loytyivat():
    # Oikeat A, B, C, D -> haun viidessä vain A ja C -> 2/4
    assert recall_at_k(["A", "X", "C", "Y", "Z"], {"A", "B", "C", "D"}, 5) == 0.5


def test_recall_huomioi_vain_k_ensimmaista():
    # B on sijalla 6, joten sitä ei lasketa recall@5:een
    assert recall_at_k(["A", "X", "Y", "Z", "W", "B"], {"A", "B"}, 5) == 0.5


def test_osumat3_kun_oikeita_vain_kaksi():
    # Vain 2 oikeaa -> paras mahdollinen on 2 osumaa -> 2/2 = 1.0
    assert osumat_at_3(["A", "B", "X"], {"A", "B"}) == 1.0


def test_osumat3_yksi_kolmesta():
    assert osumat_at_3(["A", "X", "Y"], {"A", "B", "C", "D"}) == 1 / 3


def test_testikyselyissa_on_kymmenen_ja_idt_ovat_olemassa():
    import pandas as pd
    from src.clean import SIIVOTTU

    idt = set(pd.read_csv(SIIVOTTU)["id"])
    assert len(TESTIKYSELYT) == 10
    for kysely, oikeat in TESTIKYSELYT:
        assert oikeat <= idt, f"Tuntematon id kyselyssä '{kysely}'"
