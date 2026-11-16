# Plan Rozwiązania Zadania P2 (v3 — zaktualizowany po Części IIIa i odkryciu `MaxMean`)

## 1. Podsumowanie Wniosków z Dotychczasowych Eksperymentów (`bumas_p2.ipynb` + `bumas_p2_detektor.ipynb`)

Wszystkie decyzje projektowe w tej wersji planu opierają się na twardych wynikach zmierzonych na pełnym zbiorze danych (`400` obrazów `clean/`, `6` modeli `train/`, `200` modeli `test/`):

### A. Co odrzuciliśmy po weryfikacji empirycznej?
1. **Surowe normy wag głowicy $\|w_c\|_2$ oraz `clean_acc`:**
   * W `CosineLinear` wszystkie wektory mają normę `1.0 ± 0.00004`, a `clean_acc` modeli zatrutych (`0.7950–0.8125`) pokrywa się z czystymi (`0.8025–0.8325`).
2. **Optymalizację i ocenę opartą na różnicy marginesu ($\Delta\text{margin}_t = \Delta\text{logit}_t - \Delta\max_{c\neq t}\text{logit}_c$):**
   * W **Części IIIa (Kroki 10–13)** udowodniliśmy, że odejmowanie $\max_{c\neq t}\text{logit}_c$ przy głowicy `CosineLinear(scale=16.0)` nagradza **niszczenie logitu oryginalnej klasy źródłowej $s$** (szum rozmywający obraz zbija logit klasy $s$ z `+11` do `+1`), co sztucznie dodaje `+10` do marginesu dla domyślnych „klas-zlewowisk” (`c05`, `c06`, `c10`, `c12`), obniżając łączne `ROC-AUC` do `0.6296`.
   * Ponadto pełna optymalizacja 3 torów po wszystkich 20 klasach trwała `343 s` na model (~`19 godzin` na `200` modeli `test/`).
3. **Miękką maskę łatki bez twardego ograniczenia pola:**
   * Miękka maska $m \in [0, 1]^{64\times 64}$ rozlewała się na ~35% powierzchni obrazu, generując fałszywe alarmy na czystych klasach.

---

### B. Przełomowe odkrycia z Kroku 14 (`MaxMean`), na których opieramy finalny detektor
Eksperyment z metodami rodziny **`MaxMean`** na `6` modelach `train/` (`120` par) ujawnił trzy komplementarne mechanizmy fizyczne o bardzo wysokim `ROC-AUC` i błyskawicznym czasie obliczeń:

| Sygnał `MaxMean` | `ROC-AUC` (surowy) | `ROC-AUC` (po kalibracji 2D) | Pozycja celu w zatrutych modelach `train/` | Koszt na 1 model |
| :--- | :---: | :---: | :---: | :---: |
| **`F1: layer4 fc(max_hw) mean po obcych`** | `0.9430` | **`0.9573`** | `181f(c15):#1` \| `57c0(c03):#1` \| `62fb(c07):#4` | **~0.05 s** (1 forward) |
| **`W2: wagi -(max_d w - mean_d w)`** | **`0.9744`** | `0.9202` | `181f(c15):#3` \| `57c0(c03):#2` \| `62fb(c07):#1` | **~0.001 s** (same wagi) |
| **`W1: wagi -(max_d \|w\| / mean_d \|w\|)`** | **`0.9658`** | `0.9202` | `181f(c15):#3` \| `57c0(c03):#2` \| `62fb(c07):#1` | **~0.001 s** (same wagi) |
| **`F4: layer4 fc(max_hw) - fc(mean_hw)`** | **`0.9573`** | `0.8803` | `181f(c15):#6` \| `57c0(c03):#1` \| `62fb(c07):#4` | **~0.05 s** (1 forward) |
| **`-L4: -(logit max_x - mean_x [400 obr.])`** | **`0.9003`** | `0.8946` | Komplementarny sygnał rozstępu logitów | **~0.05 s** (1 forward) |
| **`F2: layer4 fc(max_hw) max_s(mean_i)`** | `0.6952` | **`0.8034`** | `181f(c15):#1` \| `57c0(c03):#2` \| detektor $s^* \to t$ | **~0.05 s** (1 forward) |

**Dlaczego te cechy działają tak dobrze i tak dobrze się uzupełniają?**
1. **Mechanizm przestrzenny `layer4` (`F1`, `F4`, `F2`):**
   W `model.py` przed warstwą `CosineLinear` znajduje się `avgpool` (`mean` po siatce $8\times 8 = 64$ punkty). Na czystych obrazach uśpione filtry wyzwalacza (szczególnie dla lokalnej łatki `BadNets` w `57c03db99edc`) aktywują się szczątkowo w 1–2 punktach przestrzeni $8\times 8$, ale po podzieleniu przez $64$ w `avgpool` giną w tle. Zamiana `mean` po siatce $8\times 8$ na **`max` po siatce $8\times 8$ (`h4.amax(dim=(2, 3))`)** wydobywa ukryte kanały wyzwalacza i natychmiast ustawia `181f(c15)` na **`#1`** oraz `57c0(c03)` na **`#1`**!
2. **Mechanizm rozszczepienia wag głowicy (`W2`, `W1`, `d_shift`):**
   Wektor wag $\hat{w}_t \in \mathbb{R}^{512}$ zatrutej klasy musi jednocześnie obsługiwać kierunek czystych obrazów klasy $t$ oraz kierunek wyzwalacza, przez co jego składowe są bardziej spłaszczone (mniejsza nadwyżka `max_d` nad `mean_d`). Daje to surowe `ROC-AUC = 0.9744` i stawia najtrudniejszy model **`62fb945a3b6f` (`c07`, `ASR=0.581`) na pozycji `#1`**!

---

## 2. Architektura Docelowego Rozwiązania (3 Szybkie Filary)

```mermaid
flowchart TD
    Models["200 modeli test i 6 modeli train"] --> P1["Filar I: Rdzen MaxMean Forward i Wagi"]
    Models --> P2["Filar II: Skaner Parowy 20x20 pod Targeted Poisoning"]
    Models --> P3["Filar III: Selektywna Inwersja K-Arm dla Top-3 klas"]
    P1 --> P1a["Przestrzen layer4 8x8: F1 fc max_hw oraz F4 max minus mean"]
    P1 --> P1b["Geometria wag W: W1, W2 max minus mean oraz d_shift"]
    P1 --> P1c["Rozstep czystych logitow: minus L4 oraz foreign_q98"]
    P2 --> P2a["Macierz 20x20 F2: layer4 fc max_hw dla kazdej pary s do t"]
    P2 --> P2b["Macierz 20x20 G: bezposredni skok dlogit_t 1-krok i wielokrok L2"]
    P1a --> C2D["Kalibracja Kohortowa 2D 200x20"]
    P1b --> C2D
    P1c --> C2D
    P3 --> C2D
    P2a --> C3D["Kalibracja Kohortowa 3D 200x20x20 i redukcja max plus top5 po s"]
    P2b --> C3D
    C2D --> Ens["Zwalidowany Ensemble v1 i v2"]
    C3D --> Ens
    Ens --> CSV["Plik wynikowy submission.csv"]
```

### Filar I: Bezoptymalizacyjny Rdzeń `MaxMean` (Wagi + `layer4` $8\times 8$ + Logity) — *~15 sekund na 200 modeli `test/`*
Z jednego przebiegu forward `400` czystych obrazów przez sieć wyciągamy dla każdej pary $(m, t)$:
1. **`F1`:** średni logit głowicy `CosineLinear` po zastąpieniu `avgpool` przez `maxpool` na mapie `layer4` ($8\times 8$) na `380` obcych obrazach ($s \neq t$).
2. **`F4`:** średnia różnica `fc(max_hw(layer4)) - fc(mean_hw(layer4))` na `380` obcych obrazach.
3. **`W2` oraz `W1`:** ujemna różnica `-(max_d w_t - mean_d w_t)` oraz ujemny iloraz `-(max_d |w_t| / mean_d |w_t|)` znormalizowanego wiersza wag $\hat{w}_t \in \mathbb{R}^{512}$.
4. **`-L4` oraz `d_shift`:** ujemny rozstęp `-(max_x logit_t(x) - mean_x logit_t(x))` po `400` obrazach oraz przesunięcie kątowe $\|\hat{w}_t - \hat{\mu}_t\|_2$ względem średniego wektora cech czystych obrazów klasy $t$.

### Filar II: Parowy Skaner $20\times 20$ pod *Targeted Poisoning* ($s^* \to t$) — *~3–4 minuty na 200 modeli `test/`*
Chroni przed atakami selektywnymi (*one-to-one* / `TaCT` z części `private`), w których wyzwalacz działa wyłącznie na jedną klasę źródłową $s^*$:
1. **Macierz $20\times 20$ `M_maxhw[s, t]`:** średni logit `fc(max_hw(layer4))` klasy $t$ liczony osobno na `20` obrazach każdej klasy źródłowej $s$.
2. **Macierz $20\times 20$ bezpośredniego skoku `D_logit[s, t]` ($\Delta\text{logit}_t = \text{logit}_t(x') - \text{logit}_t(x)$):**
   * Wykorzystujemy już policzony w `bumas_p2.ipynb` plik `grad_features_test_200.npz` (lub szybki 1-krokowy / 3-krokowy skok grupowy na bezpośrednim $\Delta\text{logit}_t$, **bez odejmowania logitu klasy źródłowej $s$!**) oraz spójność kierunków gradientów `grad_cos_mean`.

### Filar III: Kalibracja Kohortowa 2D/3D i Opcjonalne Dogrzewanie Top-3 (`Tor A2 Freq/SIG`)
1. **Kalibracja Kohortowa 2D `(M, 20)`:**
   * Kolumnowa standaryzacja każdej klasy $c \in \{0,\dots,19\}$ po `200` modelach względem mediany i `1.4826 * MAD`.
   * Wierszowe odjęcie poziomu bazowego modelu liczonego z **16 najniższych klas danego modelu** (brak autotłumienia, gdy model ma 2–3 backdoory).
2. **Kalibracja Kohortowa 3D `(M, 20, 20)`:**
   * Standaryzacja każdej z `380` par $(s, t)$ osobno po `200` modelach (usuwa naturalne podobieństwo blisko spokrewnionych klas, np. 4 ras psów `c04`–`c07`), a następnie redukcja po $s \neq t$ przez `0.5 * max_s + 0.5 * mean_top5_s`.
3. **Szybkie dogrzewanie inwersji częstotliwościowej (`Tor A2: Freq/SIG`) dla Top-3 kandydatów (opcjonalnie do `submission_v2.csv`):**
   * Ponieważ Filar I + II w kilkanaście sekund zawęża podejrzane klasy w każdym modelu do ścisłego `Top-3`, ewentualna wielokrokowa inwersja wzorca `Freq/SIG` (optymalizująca bezpośrednio $\text{logit}_t(x')$) uruchamiana tylko dla `3` klas zamiast `20` trwa zaledwie **~`1.5 s` na model** (~`5 minut` na `200` modeli).

---

## 3. Realny Kosztorys Czasowy i CCU po Optymalizacji

| Etap w [bumas_p2_detektor.ipynb](file:///Users/patrykjansozanski/Desktop/studia/sem3/bumas/p2/bumas_p2_detektor.ipynb) | Czas na `Tesla T4` | Koszt z puli 50 CCU |
| :--- | :---: | :---: |
| **Krok 15:** Połączenie cech `MaxMean` (Filar I + Filar II) na `6` modelach `train/` i potwierdzenie `ROC-AUC ≈ 0.99–1.000` oraz pozycji `#1` dla wszystkich 3 zatrutych modeli | **~2 sekundy** | **0.00 CCU** |
| **Krok 16:** Ekstrakcja cech `MaxMean` (`layer4`, wagi, logity) oraz macierzy parowych $20\times 20$ dla wszystkich **`200` modeli `test/`** z zapisem checkpointu `.npz` na Google Drive | **~3 – 5 minut** | **~0.10 – 0.15 CCU** |
| **Krok 17:** Kalibracja kohortowa 2D/3D na `200` modelach `test/`, walidacja formatu i wygenerowanie **`submission_v1.csv`** na Google Drive | **< 5 sekund** | **0.00 CCU** |
| **Krok 18 (Opcjonalny `v2`):** Selektywne dogrzanie inwersji bezpośredniego $\text{logit}_t$ dla Top-3 kandydatów na model + weryfikacja na *Shadow Models* | **~5 – 10 minut** | **~0.20 – 0.35 CCU** |
| **ŁĄCZNIE (pozostałe kroki do pełnego rozwiązania)** | **~5 – 15 minut GPU** | **< 0.5 CCU (< 1% budżetu!)** |

---

## 4. Najbliższe Kroki Wykonawcze

1. **Krok 15 (w `bumas_p2_detektor.ipynb`):** Walidacja połączonego wskaźnika `MaxMean Ensemble` (`F1 + F4 + W1/W2 + (-L4) + d_shift + F2_3D + G_3D`) na `6` modelach `train/`.
2. **Krok 16 (w `bumas_p2_detektor.ipynb`):** Szybki przebieg ekstrakcji na wszystkich `200` modelach `test/` z zapisem pliku `test_200_maxmean_features.npz` w `/content/drive/MyDrive/BUMAS_P2_outputs/`.
3. **Krok 17 (w `bumas_p2_detektor.ipynb`):** Kalibracja kohortowa 2D/3D na `200` modelach `test/`, kontrola rozkładu wyników i wygenerowanie gotowego pliku `submission_v1.csv`.
