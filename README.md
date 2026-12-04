# Referenssihaku-agentti

**[Suomeksi](#suomeksi) · [In English](#in-english)**

> ⚠️ **Kaikki data on kuvitteellista esimerkkidataa.** Projektit, kaupungit ja luvut on keksitty tätä harjoitustyötä varten, eivätkä ne kuvaa minkään yrityksen todellisia hankkeita.
>
> ⚠️ **All data is fictional sample data.** The projects, figures and descriptions were invented for this exercise and do not describe any real company's work.

**Demo:** kysely *"koulun sisäilmaongelmien korjaus"* → haun 5 ehdokasta → kielimallin 3 valintaa ja referenssikappale (21 s).
*Demo: search results, the language model's three picks and the reference paragraph (21 s).*

https://github.com/user-attachments/assets/3a6d642e-a037-4cc8-a8e1-840d7685fcec

---

## Suomeksi

### Ongelma

Tarjouksiin tarvitaan referenssejä: aiempia projekteja, jotka muistuttavat tarjottavaa työtä. Sopivien referenssien etsiminen kymmenistä tai sadoista projekteista on hidasta, ja pelkkä hakusanahaku ei löydä projekteja, joissa sama asia on sanottu eri sanoin.

### Ratkaisu

Käyttäjä kirjoittaa tarjouspyynnön kuvauksen, esimerkiksi *"ratapihan peruskorjaus, projektinjohto, 2026"*. Työkalu:

1. **hakee** 5 sisällöltään lähintä projektia semanttisella haulla,
2. **valitsee** kielimallilla 3 parasta ja perustelee valinnat suomeksi,
3. **kirjoittaa** tarjoukseen valmiin referenssikappaleen.

Kielimalli saa käyttää vain haun antamia projekteja. Koodi tarkistaa, ettei malli keksi projekteja.

### Arkkitehtuuri

![Työnkulku: raakadata siivotaan ja muutetaan embeddingeiksi kerran. Jokainen tarjouspyyntö haetaan viiteen ehdokkaaseen. Jos API-avain on asetettu, kielimalli valitsee kolme ja koodi tarkistaa valinnat, muuten näytetään vain haun tulokset.](docs/arkkitehtuuri-fi.svg)

1. **Valmistelu (kerran):** raakadata siivotaan (`src/clean.py`), ja jokaisesta projektista lasketaan embedding paikallisella e5-mallilla. API-avainta ei tarvita.
2. **Jokainen tarjouspyyntö:** haku (`src/search.py`) palauttaa 5 lähintä projektia kosinisamankaltaisuudella. Jos `.env`-tiedostossa on API-avain, kielimalli (`src/agent.py`) valitsee 3 ja kirjoittaa referenssikappaleen. Koodi tarkistaa, että valitut id:t ovat ehdokkaiden joukossa, ja pysäyttää vastauksen, jos ne eivät ole. Ilman avainta käyttöliittymä (`app.py`) näyttää vain haun tulokset.

| Tiedosto | Tehtävä |
|---|---|
| `src/clean.py` | Datan siivous pandasilla, yksi funktio per virhetyyppi |
| `src/search.py` | Semanttinen haku: embeddingit ja kosinisamankaltaisuus |
| `src/agent.py` | Kielimallin ohjaus, JSON-vastaus ja hallusinaatiotarkistus |
| `tests/eval.py` | Arviointi: 10 testikyselyä, recall@5 ja osumat@3 |
| `tests/test_*.py` | Yksikkötestit (24 kpl), ilman API-kutsuja |
| `app.py` | Streamlit-käyttöliittymä |

### Mittaustulokset

Arviointi: 10 testikyselyä, joille oikeat projektit päätettiin etukäteen datan perusteella. Kyselyt on muotoiltu pääosin eri sanoin kuin projektien kuvaukset, mutta osa on lähellä projektien nimiä (esim. "koulun sisäilmaongelmien korjaus" ja "Koulun sisäilmakorjaus").

- **recall@5**: kuinka suuri osa oikeista projekteista on haun 5 ehdokkaan joukossa.
- **osumat@3**: kuinka moni käyttäjälle näytetyistä kolmesta on oikea, suhteessa parhaaseen mahdolliseen.

| Menetelmä | recall@5 | osumat@3 |
|---|---|---|
| Haku, lähtötaso (`paraphrase-multilingual-MiniLM-L12-v2`) | 0.69 | 0.58 |
| Haku (`multilingual-e5-small`) | 0.82 | 0.83 |
| **Haku + LLM (`claude-sonnet-5-5`)** | **0.82** | **0.90** |

Tulokset ovat komennon `python -m tests.eval --llm` tuloste (yksi ajo). Lukuja ei ole arvioitu tai keksitty. Ajossa käytettiin mallia `claude-sonnet-5-5`. Tiedoston `.env.example` oletusmalli on `claude-opus-5-5`, joten tulos voi poiketa, jos mallia ei vaihda.

**Mitä LLM lisäsi:** recall@5 on sama, koska malli valitsee haun antamista ehdokkaista eikä voi löytää uusia. Käyttäjälle näytettävien kolmen osuvuus nousi 0.83:sta 0.90:een. Ero syntyi kahdesta kyselystä, joissa malli hylkäsi haun nostaman väärän ehdokkaan:
- *"talousveden hankinta ja vedenottamo"*: haku nosti ensimmäiseksi jätevesiprojektin (P048), mutta malli jätti sen pois (0.67 → 1.0).
- *"ratapihan peruskorjaus liikenteen aikana"*: malli jätti pois ratasillan (P012) ja valitsi ratapihaprojektit (0.67 → 1.0).

Muissa kahdeksassa kyselyssä tulos oli sama kuin pelkällä haulla.

**Mallin valinta:** ensimmäinen, yleiskäyttöinen malli jätti kyselyn *"ratapihan peruskorjaus, projektinjohto, 2026"* parhaan osuman (P001) sijalle 33. Hakuun koulutettu e5-malli nosti sen sijalle 1. Arviointi vahvisti eron: recall@5 nousi 0.69:stä 0.82:een.

**Siivous:** 51 riviä → 50 projektia, 11 korjausta (merkistö, kirjoitusasu, desimaalipilkku, kaksoiskappale, puuttuvat arvot). Puuttuvia arvoja ei keksitty: laajuus jätettiin tyhjäksi ja tekstikentät merkittiin "ei tiedossa".

### Käyttö

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m src.clean                     # siivoa data
python -m src.search "koulun sisäilmakorjaus"   # haku komentoriviltä
python -m pytest tests/ -v              # yksikkötestit
python -m tests.eval                    # arviointi (ilmainen)
streamlit run app.py                    # käyttöliittymä
```

Kielimalliosio vaatii API-avaimen: kopioi `.env.example` nimelle `.env` ja täytä avain. Sen jälkeen:

```bash
python -m src.agent "ratapihan peruskorjaus, projektinjohto, 2026"
python -m tests.eval --llm              # arviointi myös LLM:llä (maksullinen)
```

Hakumalli (noin 450 Mt) ladataan Hugging Facesta ensimmäisellä käyttökerralla.

### Rajoitukset

- **Pieni ja kuvitteellinen data:** 50 projektia. Tulokset eivät kerro, miten työkalu toimisi oikealla, laajemmalla aineistolla.
- **Pieni testijoukko:** 10 kyselyä. Yksi kysely muuttaa keskiarvoa 0.1 verran, joten pienet erot voivat olla sattumaa.
- **Sama tekijä datalle ja testeille:** oikeat vastaukset on päättänyt sama henkilö, joka teki datan. Oikeassa käytössä ne pitäisi määrittää alan asiantuntijan kanssa.
- **Azure OpenAI -tuki on testaamatta:** koodi tukee sekä Claudea että Azure OpenAI:ta, mutta vain Claude-polkua on ajettu oikeaa palvelua vasten. Azure-kutsua ei ole ajettu, eivätkä yksikkötestit kata sitä.
- **LLM-tulos on yhdestä ajosta:** kielimalli voi vastata joka kerta hieman eri tavalla, eikä ajoa ole toistettu. Ero 0.83 → 0.90 syntyi kahdesta kyselystä, joten se on suuntaa antava eikä tilastollisesti varma.
- **Hallusinaatiotarkistus kattaa id:t, ei tekstiä:** koodi varmistaa, että valitut projektit ovat ehdokkaiden joukossa, mutta ei tarkista referenssikappaleen lauseita. Ensimmäisessä oikeassa ajossa malli kirjoitti projektin P001 toteutetun "projektinjohtourakkana", vaikka datassa lukee vain rooli "projektinjohto". Projektinjohtourakka on oma sopimusmuotonsa, joten väite ei perustu lähteeseen. Muut kappaleen faktat (kaupungit, laajuus, työn sisältö) täsmäsivät dataan. Teksti on tarkistettava ennen käyttöä.
- **Haku ei erota kaikkia käsitteitä:** esimerkiksi kyselyssä "talousveden hankinta" ensimmäiseksi nousi jätevesiprojekti. Kyselyssä "terveyskeskus" rautatieaseman matkakeskus (P009) sai saman pisteen (0.830) kuin sairaalaprojekti (P026), luultavasti yhteisen sanan "keskus" takia. Siksi kiinteä pistekynnys ei erottelisi oikeita ja vääriä osumia.
- **Haku ei osaa vastata "ei löytynyt":** se palauttaa aina 5 projektia. Kyselyyn "uimahalli", jolle datassa ei ole yhtään sopivaa projektia, tuli 5 aiheeseen liittymätöntä projektia (pisteet 0.784–0.801). Koska kielimallin ohje vaatii valitsemaan tasan 3, malli joutuisi tällöin valitsemaan sopimattomia referenssejä.

### Jatkokehitys

1. Toista haku + LLM -arviointi useita kertoja ja raportoi keskiarvo ja vaihtelu.
2. Salli kielimallin valita 0–3 projektia ja vastata "ei sopivia referenssejä", kun mikään ehdokas ei vastaa tarjouspyyntöä. Lisää arviointiin kyselyitä, joihin oikea vastaus on "ei mitään".
3. Hybridihaku: yhdistä embeddingit ja avainsanahaku (esim. BM25), jotta täsmälliset termit painavat enemmän.
4. Suodattimet: toimiala, vuosi, rooli ja laajuus hakua rajaamaan.
5. Laajempi testijoukko, jonka oikeat vastaukset määrittää alan asiantuntija.
6. Lauseiden tarkistus: varmista, että jokainen referenssikappaleen väite löytyy lähdedatasta.
7. Vektoritietokanta (esim. pgvector), jos projekteja on tuhansia.

---

## In English

### Problem

Tenders need references: past projects that resemble the work being bid for. Finding suitable references among dozens or hundreds of projects is slow, and plain keyword search misses projects where the same thing is described in different words.

### Solution

The user types a short description of the call for tenders, e.g. *"ratapihan peruskorjaus, projektinjohto, 2026"* (railway yard renovation, project management, 2026). The tool:

1. **retrieves** the 5 most similar projects using semantic search,
2. **selects** the 3 best with a language model and justifies the choice in Finnish,
3. **writes** a reference paragraph ready to paste into the tender.

The language model may only use the projects returned by the search. The code verifies that the model does not invent projects.

### Architecture

![Workflow: raw data is cleaned and turned into embeddings once. Every call for tenders is searched for five candidates. If an API key is set, the language model picks three and the code validates the picks; otherwise only the search results are shown.](docs/arkkitehtuuri-en.svg)

1. **Preparation (once):** the raw data is cleaned (`src/clean.py`) and an embedding is computed for each project with a local e5 model. No API key is needed.
2. **Every call for tenders:** the search (`src/search.py`) returns the 5 nearest projects by cosine similarity. If an API key is set in `.env`, the language model (`src/agent.py`) picks 3 and writes the reference paragraph. The code checks that the selected ids are among the candidates and stops the answer if they are not. Without a key, the user interface (`app.py`) shows the search results only.

| File | Purpose |
|---|---|
| `src/clean.py` | Data cleaning with pandas, one function per error type |
| `src/search.py` | Semantic search: embeddings and cosine similarity |
| `src/agent.py` | Prompting, JSON output and hallucination check |
| `tests/eval.py` | Evaluation: 10 test queries, recall@5 and hits@3 |
| `tests/test_*.py` | Unit tests (24), no API calls |
| `app.py` | Streamlit user interface |

### Results

Evaluation: 10 test queries whose correct projects were decided in advance from the data. The queries are mostly worded differently from the project descriptions, but some are close to project names (e.g. "koulun sisäilmaongelmien korjaus" and "Koulun sisäilmakorjaus").

- **recall@5**: share of the correct projects found among the 5 search candidates.
- **hits@3** (`osumat@3`): how many of the 3 projects shown to the user are correct, relative to the best possible.

| Method | recall@5 | hits@3 |
|---|---|---|
| Search, baseline (`paraphrase-multilingual-MiniLM-L12-v2`) | 0.69 | 0.58 |
| Search (`multilingual-e5-small`) | 0.82 | 0.83 |
| **Search + LLM (`claude-sonnet-5-5`)** | **0.82** | **0.90** |

The figures are the output of `python -m tests.eval --llm` (one run). No figures have been estimated or invented. The run used `claude-sonnet-5-5`. The default model in `.env.example` is `claude-opus-5-5`, so results may differ unless the model is changed.

**What the LLM added:** recall@5 is unchanged because the model chooses from the search candidates and cannot find new ones. The accuracy of the three projects shown to the user rose from 0.83 to 0.90. The difference came from two queries where the model rejected a wrong candidate ranked high by the search:
- *"talousveden hankinta ja vedenottamo"* (drinking water supply): the search ranked a wastewater project (P048) first, but the model left it out (0.67 → 1.0).
- *"ratapihan peruskorjaus liikenteen aikana"* (railway yard renovation during traffic): the model left out a railway bridge (P012) and chose the railway yard projects (0.67 → 1.0).

In the other eight queries the result was the same as with search alone.

**Model choice:** the first, general-purpose model ranked the best match (P001) for *"ratapihan peruskorjaus, projektinjohto, 2026"* at position 33. The retrieval-trained e5 model ranked it first. The evaluation confirmed the difference: recall@5 rose from 0.69 to 0.82.

**Cleaning:** 51 rows → 50 projects, 11 fixes (encoding, spelling, decimal comma, duplicate, missing values). Missing values were not invented: project size was left empty and text fields were marked "ei tiedossa" (unknown).

### Usage

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m src.clean                     # clean the data
python -m src.search "koulun sisäilmakorjaus"   # search from the command line
python -m pytest tests/ -v              # unit tests
python -m tests.eval                    # evaluation (free)
streamlit run app.py                    # user interface
```

The language-model step needs an API key: copy `.env.example` to `.env` and fill in the key. Then:

```bash
python -m src.agent "ratapihan peruskorjaus, projektinjohto, 2026"
python -m tests.eval --llm              # evaluation including the LLM (paid)
```

The search model (about 450 MB) is downloaded from Hugging Face on first use.

### Limitations

- **Small, fictional dataset:** 50 projects. The results do not show how the tool would perform on real, larger data.
- **Small test set:** 10 queries. One query moves the average by 0.1, so small differences may be noise.
- **Same author for data and tests:** the correct answers were chosen by the person who created the data. In real use they should be defined with a domain expert.
- **Azure OpenAI support is untested:** the code supports both Claude and Azure OpenAI, but only the Claude path has been run against the real service. The Azure call has not been run, and the unit tests do not cover it.
- **The LLM result is from one run:** the model can answer slightly differently each time, and the run has not been repeated. The 0.83 → 0.90 difference came from two queries, so it is indicative rather than statistically certain.
- **Hallucination check covers ids, not text:** the code verifies that the selected projects are among the candidates, but does not check the sentences of the reference paragraph. In the first real run, the model wrote that project P001 was delivered as a "projektinjohtourakka" (construction management contract), although the data only says the role was "projektinjohto" (project management). That is a specific contract type, so the claim is not supported by the source. The other facts in the paragraph (cities, size, scope of work) matched the data. The text must be reviewed before use.
- **Search does not separate all concepts:** for example, for "talousveden hankinta" (drinking water supply) a wastewater project ranked first. For "terveyskeskus" (health centre), a railway travel centre (P009) scored the same (0.830) as a hospital project (P026), probably because of the shared word "keskus" (centre). A fixed score threshold would therefore not separate right and wrong matches.
- **Search cannot answer "nothing found":** it always returns 5 projects. For "uimahalli" (swimming hall), which has no matching project in the data, it returned 5 unrelated projects (scores 0.784–0.801). Because the prompt requires the model to pick exactly 3, the model would then have to pick unsuitable references.

### Future work

1. Repeat the Search + LLM evaluation several times and report the mean and variation.
2. Let the model pick 0–3 projects and answer "no suitable references" when no candidate matches the request. Add evaluation queries whose correct answer is "none".
3. Hybrid search: combine embeddings with keyword search (e.g. BM25) so that exact terms weigh more.
4. Filters: sector, year, role and size to narrow the search.
5. A larger test set with correct answers defined by a domain expert.
6. Sentence-level checking: verify that every claim in the reference paragraph is found in the source data.
7. A vector database (e.g. pgvector) if there are thousands of projects.
