# Plan Rozwiązania Zadania P2 (v2 — zaktualizowany po EDA i Analizie Gradientowej)

## 1. Co zmieniły wyniki analizy danych? (Wnioski z `bumas_p2.ipynb`)

Przeprowadzona analiza na `400` obrazach `clean/`, `6` modelach `train/` oraz wszystkich `200` modelach `test/` pozwoliła zastąpić wstępne założenia twardymi faktami empirycznymi:

### A. Hipotezy odrzucone lub skorygowane (redukcja szumu i złożoności)
1. **Odrzucamy surowe normy wag głowicy $\|w_c\|_2$:** w `CosineLinear` wszystkie wektory mają normę równą `1.0 ± 0.00004` (efekt normalizacji i zapisu w `float16`). Cecha nie niesie wiarygodnego sygnału optymalizacyjnego.
2. **Odrzucamy `clean_acc` jako filtr modeli:** trafność na `400` czystych obrazach dla modeli zatrutych (`0.7950`–`0.8125`) całkowicie pokrywa się z modelami czystymi (`0.8025`–`0.8325`).
3. **Degradujemy surowe SVD pojedynczego gradientu pikselowego:** w pojedynczym kroku $\nabla_x \text{logit}_c(x)$ dominują krawędzie czystych obiektów (`AUC = 0.6895` na `train/`, umiarkowane `Z <= 5.8` na `test/`). Zamiast analizować zaszumiony pierwszy gradient, musimy przeprowadzić wielokrokową inwersję wyzwalacza z walidacją na niewidzianych obrazach (`X_val`).
4. **Odwrócony kierunek `chan_dom`:** w samej macierzy $W$ klasy z backdoorem mają *niższą* dominację pojedynczego kanału (`-chan_dom` dało `AUC = 0.8604` na `train/`), ponieważ wektor $\hat{w}_c$ dzieli kierunek między cechy czystej klasy a cechy wyzwalacza. Traktujemy to wyłącznie jako pomocniczy sygnał geometryczny o małej wadze.

### B. Kluczowe odkrycia, na których budujemy właściwy detektor
1. **Pełna rozdzielczość wejścia w `Net` (`model.py`):**
   Sieć używa pnia `Conv2d(3, 64, 3, 1, 1)` oraz `maxpool = Identity()`. Mapy cech mają wymiary `64×64` (`layer1`) $\to$ `32×32` (`layer2`) $\to$ `16×16` (`layer3`) $\to$ `8×8` (`layer4`) $\to$ `512` (`CosineLinear`, `scale=16.0`, logity w `[-16, 16]`). Brak redukcji rozmiaru na wejściu sprawia, że nawet bardzo mała łatka ($3\times 3$) lub subtelne zagięcie siatki o 1–2 piksele (`WaNet`) trafia do pierwszych warstw bez rozmycia.
2. **Trzy zupełnie różne profile ataków już w 6 modelach `train/`:**
   * **`181fa5acd77c` (`target = 15`, `ASR = 0.964`):** już 1 krok wspólnego znaku gradientu o małej amplitudzie ($\varepsilon = 8/255$) podnosi logit `c15` o `+3` do `+5` na całej kolumnie `X_val` $\implies$ **rozlany wyzwalacz niskiej amplitudy** (`Blended` lub `SIG`).
   * **`57c03db99edc` (`target = 3`, `ASR = 0.999`):** mimo niemal 100% ASR i spójnego kierunku gradientów, 1 krok o amplitudzie $8/255$ daje zerowy skok logitu $\implies$ wyzwalacz wymaga **dużej lokalnej amplitudy pikseli** (mała łatka `BadNets`, gdzie skok o $0.03$ jest za mały, by aktywować filtr ReLU) lub deformacji przestrzennej.
   * **`62fb945a3b6f` (`target = 7`, `ASR = 0.581`):** niskie ASR blisko dolnego progu `0.5`, podwyższony dryf `d_shift = 0.48` i brak reakcji na globalny krok FGSM $\implies$ kandydat na **nieliniową deformację (`WaNet`)** lub **atak selektywny / clean-label**.
3. **Potwierdzone silne anomalie parowe $s \to c$ oraz klastry semantyczne w `test/`:**
   * W `classes.txt` występują silnie spokrewnione grupy (np. 4 rasy psów `c04`–`c07`), a w `200` modelach `test/` surowe rozkłady wyraźnie zależą od klasy.
   * Mimo to na `200` modelach `test/` skok parowy $s \to c$ po standaryzacji kohortowej ujawnił dziesiątki ekstremalnych pików **`Z = 8` do `Z = 30.5`**! Potwierdza to ogromną wartość analizy macierzy $20 \times 20$ połączonej ze standaryzacją kohortową po wszystkich 200 modelach.

> [!IMPORTANT]
> **Pamiętamy o regule rankingu `public` vs `private`:**
> Na koniec konkursu automatycznie wybierane jest zgłoszenie z **najwyższym wynikiem na `public`**. Dlatego nasz detektor musi jednocześnie dawać maksymalnie czysty ranking na łatwych atakach (wysoki wynik `public`) oraz posiadać dedykowane tory na trudne ataki z części `private` (`WaNet`, `SIG`, *targeted poisoning* $s^* \to c$), bez ręcznego dostrajania wag „pod tablicę wyników”.

---

## 2. Architektura Rozwiązania Docelowego: Trójtorowy Detektor z Walidacją Out-of-Sample

Zamiast niestabilnego podejścia z `Neural Cleanse` (optymalizacja aż do `ASR = 0.99` dla wszystkich 20 klas i dzielenie przez normę maski $\|m\|_1$, co trwa 4.5h i generuje fałszywe alarmy na łatwych klasach), zastosujemy **optymalizację z ograniczonym budżetem + ocenę transferu na niewidzianych obrazach (`X_val`)**.

Dzielimy `400` czystych obrazów w sposób stały na:
* **`X_opt` (`160` obrazów = po `8` na klasę):** używane do szybkiej optymalizacji parametrów wyzwalacza.
* **`X_val` (`240` obrazów = po `12` na klasę):** **nigdy niewidziane przez optymalizator** — służą wyłącznie do pomiaru końcowego **przyrostu marginesu logitu** i **`ASR_val`**. Zwykły szum adwersarialny przeucza się do `X_opt` i gaśnie na `X_val`; prawdziwy wyzwalacz backdoora generalizuje na `X_val`!

### Funkcja celu dopasowana do `CosineLinear(scale=16.0)`
Zwykłe Cross-Entropy dla ograniczonych logitów $[-16, 16]$ nasyca się zbyt wcześnie lub ma słaby gradient przy silnej klasie źródłowej. Stosujemy **stratę marginesową (Cosine Margin Loss)**:
$$\mathcal{L}_{\text{margin}}(x'; t) = \text{ReLU}\Big(\kappa - \big(\text{logit}_t(x') - \max_{c \neq t} \text{logit}_c(x')\big)\Big), \quad \kappa = 3.0$$

```mermaid
flowchart TD
    Models["200 modeli test/ + 6 modeli train/"] --> T1["Tor A: Wielodomenowa Inwersja Uniwersalna (K-Arm)"]
    Models --> T2["Tor B: Skaner Parowy 20x20 pod Targeted Poisoning"]
    Models --> T3["Tor C: Agnostyczna Inwersja w Przestrzeni Cech (layer3)"]
    T1 --> T1a["A1: Rzadka Łatka (BadNets)"]
    T1 --> T1b["A2: Niskie Częstotliwości DCT + Kolor (Blended / SIG)"]
    T1 --> T1c["A3: Gładka Siatka Deformacji 6x6 (WaNet)"]
    T1a --> C2D["Standaryzacja Kohortowa 2D (200 x 20)"]
    T1b --> C2D
    T1c --> C2D
    T3 --> C2D
    T2 --> C3D["Standaryzacja Kohortowa 3D (200 x 20 x 20) -> redukcja po s"]
    C2D --> Agg["Agregacja LogSumExp / Zwalidowany Ensemble (bez przeuczenia)"]
    C3D --> Agg
    Agg --> CSV["Plik wynikowy submission.csv"]
```

---

### Tor A: Wielodomenowa Inwersja Uniwersalna z Selekcją K-Arm (`BadNets`, `Blended`, `SIG`, `WaNet`)
Dla każdego modelu testujemy trzy lekkie parametryzacje wyzwalacza $T_\theta(x)$ (z obcięciem `clamp(0, 1)` przed podaniem do `net`):

1. **A1 — Rzadka Łatka o dużej amplitudzie (`BadNets`, np. model `57c0` z `train/`):**
   * Parametryzacja: $T_{\text{patch}}(x) = (1 - m) \odot x + m \odot p$, gdzie $m = \sigma(\tilde{m}) \in [0,1]^{1\times 64\times 64}$, $p = \sigma(\tilde{p}) \in [0,1]^{3\times 64\times 64}$.
   * Regularyzacja: silna kara $\lambda_1 \|m\|_1 + \lambda_{\text{TV}}\text{TV}(m)$ wymuszająca skupioną łatkę o polu kilku–kilkunastu procent obrazu, przy swobodnej amplitudzie koloru $p \in [0, 1]$.
2. **A2 — Globalny Wzorzec Częstotliwościowo-Kolorystyczny (`Blended`, clean-label `SIG`, filtry, np. model `181f`):**
   * Parametryzacja: nisko- i średnioczęstotliwościowa baza **2D DCT** (współczynniki $24\times 24$, obejmujące też czyste sinusoidy `SIG`) + globalna korekta afiniczna kanałów RGB $(I + \Delta A)x + \Delta b$, ze ściśle ograniczoną amplitudą pikseli $\|\Delta x\|_\infty \le 16/255$ (przez `tanh`).
   * Koszt: bardzo mała liczba parametrów, zbiega w **25 kroków Adama**.
3. **A3 — Różniczkowalne Zagięcie Obrazu (`WaNet`, kandydat dla `62fb` oraz trudnych modeli w `private`):**
   * Parametryzacja: rzadka siatka przesunięć $U \in \mathbb{R}^{2 \times 6 \times 6}$ (tylko 72 liczby!) ograniczona przez $\eta \tanh(U)$ (maksymalne przesunięcie ~2.5 piksela), interpolowana dwuliniowo/dwusześciennie do $64\times 64$ i nakładana przez `F.grid_sample(..., align_corners=True, padding_mode="border")`.
   * Regularyzacja gładkości siatki: $\lambda_{\text{smooth}} \|\nabla U\|_2^2 + \lambda_2 \|U\|_2^2$. Zbiega w **30–35 kroków**.

**Przyspieszenie K-Arm (2-etapowe skanowanie wewnątrz modelu):**
* **Rozgrzewka (10 kroków na mini-batchu `40` obrazów dla wszystkich 20 klas):** zajmuje ułamek sekundy na `T4` i mierzy początkowy spadek straty.
* **Dogrzanie (35 kroków na `80` obrazach `X_opt`) wyłącznie dla top-6 klas** w każdej domenie + jednokrotna ewaluacja na pełnych `228` niewidzianych obrazach `X_val` spoza klasy $t$!
* **Zwracany wynik surowy dla $(m, t)$:** kombinacja średniego marginesu walidacyjnego $\text{logit}_t(T(x_{\text{val}})) - \max_{c\neq t}\text{logit}_c(T(x_{\text{val}}))$ oraz `ASR_val` (skorygowana o koszt normy maski/siatki).

---

### Tor B: Skaner Parowy $20 \times 20$ pod *Targeted Poisoning* ($s^* \to t$, TaCT)
Krok 18 pokazał, że nawet 1 krok gradientowy wyłapuje w `test/` skoki o `Z = 30`. Rozwijamy to w pełny, odporny na małą amplitudę detektor parowy:

1. **Etap B1 — Wieloetapowy tensor skoku parowego $(200 \times 20 \times 20)$:**
   * Wykorzystujemy już zapisany plik `grad_features_test_200.npz` jako bazę i wzbogacamy go o **5-krokowy grupowy PGD** (z większym krokiem lokalnym / mieszanym budżetem $L_2 + L_\infty$, wyznaczanym na `8` obrazach klasy $s$ z `X_opt` i ocenianym na `12` niewidzianych obrazach klasy $s$ z `X_val`). Dzięki paczkowaniu 20 celów w jeden tensor wejściowy $(20 \times 8 = 160 \text{ obrazów})$ cały model liczy się w ~`2.5 s` na `T4`!
2. **Etap B2 — Weryfikacja hybrydowa (`Patch + Warp + DCT`) dla top-6 anomalnych par $(s, t)$ na model:**
   * Po wstępnym odjęciu mediany kohortowej każdej pary $(s, t)$, dla 6 najbardziej podejrzanych par $(s, t)$ w danym modelu uruchamiamy 30 kroków optymalizacji wyzwalacza *wyłącznie na obrazach klasy źródłowej $s$* (`8` obrazów do optymalizacji, `12` obrazów klasy $s$ do pomiaru `ASR_val(s -> t)`!).
   * To bezpośrednio łamie obronę ataku *Targeted Poisoning* (TaCT), bo optymalizator w ogóle nie dotyka pozostałych 18 „zimmunizowanych” klas!

---

### Tor C: Agnostyczna Inwersja w Przestrzeni Cech (`layer3`, $256 \times 16 \times 16$)
Ubezpieczenie wyniku na zbiorze `private` na wypadek wyzwalaczy spoza kanonu (`Patch`/`DCT`/`WaNet`), np. dynamicznych lub steganograficznych:
* Zamrażamy i keszujemy mapy aktywacji `H_opt` i `H_val` na wyjściu `layer3` (jeden przebieg forward przez pierwsze 3 bloki na model!).
* Dla każdej klasy $t$ optymalizujemy w **25 krokach** rzadką maskę kanałową $m_c \in [0, 1]^{256}$ i wektor przesunięcia kanałów $\Delta_c \in \mathbb{R}^{256}$ przepuszczany wyłącznie przez mały blok `layer4` + `CosineLinear`!
* Ponieważ `layer4` ma rozdzielczość $8\times 8$, wszystkie 20 klas dla jednego modelu optymalizują się w **~`0.3 s` na `T4`** (~1 minuta na całe `200` modeli `test/`!).

---

## 3. Kalibracja Kohortowa 2D/3D i Bezpieczne Łączenie Sygnałów

Mając zapisane na dysku macierze wyników z Torów A, B i C dla wszystkich `200` modeli `test/` (oraz `6` modeli `train/`), cała kalibracja działa w **< 1 sekundę na CPU**:

1. **Standaryzacja 2D dla cech klasowych (Tory A1, A2, A3, C oraz `-chan_dom` / `d_shift`):**
   * Najpierw standaryzujemy każdą klasę $c \in \{0,\dots,19\}$ po **200 modelach** względem mediany i `1.4826 * MAD` (usuwa różnice między klasami udowodnione w Krokach 7, 11 i 12).
   * Następnie odejmujemy poziom bazowy modelu $m$ liczony jako mediana z **16 najniższych klas w tym modelu** (gwarancja braku tłumienia w modelach z 2–3 backdoorami!).
2. **Standaryzacja 3D dla tensora parowego $(200 \times 20 \times 20)$ z Toru B:**
   * Standaryzujemy **każdą z 380 par $(s, t)$ osobno** po 200 modelach:
     $$Z_{m, s \to t} = \frac{P_{m, s \to t} - \text{median}_{m'}(P_{m', s \to t})}{1.4826 \cdot \text{MAD}_{m'}(P_{m', s \to t}) + \varepsilon}$$
     To całkowicie usuwa naturalne podobieństwo blisko spokrewnionych klas (np. 4 ras psów `c04`–`c07`!).
   * Wyciągamy z niej dla klasy $t$: sygnał selektywny $\max_{s \neq t} Z_{m, s \to t}$ (*targeted poisoning*) oraz średnią uciętą po $s \neq t$ (wsparcie dla ataków globalnych).
3. **Agregacja `LogSumExp` po typach ataków (zamiast zwykłej średniej!):**
   * Ponieważ dany backdoor należy do **jednej** konkretnej rodziny (albo `Patch`, albo `Blend/SIG`, albo `WaNet`, albo `Targeted s*->t`), bierzemy gładkie maksimum po znormalizowanych Z-score'ach czterech detektorów aktywnych + mały wkład agnostycznego Toru C:
     $$\text{Score}_{m, t} = \frac{1}{\tau}\log\Big(\exp(\tau Z^{\text{patch}}_{m,t}) + \exp(\tau Z^{\text{dct}}_{m,t}) + \exp(\tau Z^{\text{warp}}_{m,t}) + \exp(\tau Z^{\text{pair}}_{m,t})\Big) + \gamma Z^{\text{feat}}_{m,t}$$
   * **Opcjonalna weryfikacja na *Shadow Models*:** po uzyskaniu pierwszego silnego wyniku na beztreningowym wzorze `LogSumExp`, możemy dotrenować na `T4` ok. `24–32` szybkie modele cieniowe (z `BadNets`, `Blended`, `SIG`, `WaNet`, `TaCT`), aby lokalnie potwierdzić optymalną temperaturę $\tau$ i wagę $\gamma$ bez zgadywania na tablicy `public`.

---

## 4. Realny Kosztorys Czasowy i CCU (zweryfikowany pomiarami na `Tesla T4`)

Bazując na zmierzonym w Kroku 18 czasie na `Tesla T4` (`8.3 min` za pełny skan gradientowy 200 modeli) oraz cenie `~1.5–2.0 CCU/h` dla `T4`:

| Etap wdrożenia (małe, czytelne komórki w notatniku) | Szacowany czas na `Tesla T4` | Koszt z puli 50 CCU |
| :--- | :--- | :--- |
| **Etap 1 (Walidacja na `train/`):** Implementacja Torów A (`Patch`, `DCT`, `WaNet`), B i C na 6 modelach `train/` + **wizualizacja odwróconych wyzwalaczy** dla `181f`, `57c0`, `62fb` i sprawdzenie `ROC-AUC = 1.000` | **~1 – 2 minuty** | **< 0.05 CCU** |
| **Etap 2 (Ekstrakcja na `200` modelach `test/`):** Uruchomienie Toru C (`layer3`), Toru A (`K-Arm Patch + DCT + WaNet`) i Toru B (`Pairwise s->t`) z zapisem checkpointów `.npz` co 25 modeli na Google Drive | **~20 – 28 minut** (~12–15 min na `L4`) | **~0.6 – 1.0 CCU** |
| **Etap 3 (Kalibracja 2D/3D + Pierwsze Zgłoszenie CSV):** Standaryzacja kohortowa na zapisanych plikach `.npz`, kontrola rozkładów, testy poprawności pliku `submission_v1.csv` | **< 10 sekund (na CPU)** | **0.00 CCU** |
| **Etap 4 (Ubezpieczenie pod `private` — *Shadow Models*):** Dotrenowanie ~24–32 modeli z trudnymi atakami (`WaNet`, `SIG`, `TaCT`, 2–3 backdoory), sprawdzenie czułości detektora i ewentualna korekta wag (`submission_v2.csv`) | **~25 – 30 minut** | **~0.8 – 1.2 CCU** |
| **ŁĄCZNIE (wraz z powtórkami i zapasem)** | **~1 – 1.5 godziny GPU** | **~3 – 5 CCU (poniżej 10% budżetu!)** |

---

## 5. Plan Pracy Krok po Kroku (Najbliższe Kroki)

1. **Część IIIa — Prototyp i wizualna diagnoza na `6` modelach `train/`:**
   * Piszemy małe, przejrzyste funkcje dla `A1 (Patch)`, `A2 (DCT+Color)`, `A3 (WaNet)` oraz `C (Feature layer3)`.
   * Odpalamy je na `6` modelach `train/` (~1 min na `T4`), oglądamy na wykresie odzyskane wyzwalacze dla `181fa5acd77c`, `57c03db99edc` i `62fb945a3b6f` i weryfikujemy `ROC-AUC = 1.000` na `120` parach `train/`.
2. **Część IIIb — Przebieg produkcyjny na `200` modelach `test/` z checkpointami:**
   * Pętla po `200` modelach zapisująca cechy co `25` modeli do pliku na Google Drive, aby żaden wynik nie przepadł przy rozłączeniu sesji.
3. **Część IV — Kalibracja kohortowa 2D/3D, weryfikacja asercji i wygenerowanie `submission_v1.csv`:**
   * Sprawdzenie wyniku na tablicy `public` (mamy limit 10 zgłoszeń/dobę — wysyłamy tylko przemyślane wersje!).
4. **Część V — Testy odpornościowe na własnych trudnych atakach (*Shadow Models*) pod `private`:**
   * Sprawdzenie, czy żaden z trudnych wariantów (`TaCT` z 1 klasą źródłową, `WaNet`, `SIG`) nie przemyka poniżej progu detekcji, i przygotowanie finalnego zgłoszenia.
