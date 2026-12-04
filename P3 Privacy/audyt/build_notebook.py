"""Zbuduj samodzielny notatnik z istniejących danych i skryptów."""
import json
import uuid
from pathlib import Path


cells = []


def markdown(text):
    cells.append({"cell_type": "markdown", "id": uuid.uuid4().hex[:8], "metadata": {}, "source": text.strip().splitlines(True)})


def code(text):
    cells.append({"cell_type": "code", "id": uuid.uuid4().hex[:8], "execution_count": None, "metadata": {}, "outputs": [], "source": text.strip().splitlines(True)})


markdown("""# Audyt BUMAS-mini

## W skrócie

Na 1000 odłożonych rekordach metoda LOSS wykryła 14 ze 160 użytych przykładów przy 42 błędach. To 8,75% wykrytych i dokładnie 5% błędnych wskazań wśród nieużytych. Poniżej sprawdzamy, jak często taki wynik daje losowa kolejność. Dalej opisujemy doświadczenia z dokumentacją i z sygnałem obrazu.

**Granica wniosków.** Paczka nie zawiera rejestru treningu. Porównanie dokumentacji jest symulacją zbudowaną z jawnych etykiet. Liczby z tej części nie są wynikiem konkursowym dla `test.jsonl`.

Uruchamiaj komórki po kolei. Foldery `audyt` i `p3_student` powinny leżeć obok siebie. Potrzebne biblioteki to `pandas`, `matplotlib`, `torch`, `transformers==5.23.0`, `Pillow` i `numpy`.""")

markdown("""## 1. Sprawdzamy zawartość paczki

Liczymy wiersze i sprawdzamy, czy wszystkie zdjęcia oraz identyfikatory są na miejscu.""")

code('''from pathlib import Path
import sys
import pandas as pd
import matplotlib
matplotlib.use("module://matplotlib_inline.backend_inline")
import matplotlib.pyplot as plt
from IPython.display import display

ROOT = Path.cwd()
if not (ROOT / "p3_student").exists():
    ROOT = ROOT.parent
DATA = ROOT / "p3_student"
sys.path.insert(0, str(ROOT / "audyt"))
from profil import rekordy, tabela

known = rekordy(DATA / "known.jsonl")
test = rekordy(DATA / "test.jsonl")
sources = tabela(DATA / "sources.csv")
source_names = {row["source"] for row in sources}
print("known:", len(known), "test:", len(test))
print("Użyte w known:", sum(row["member"] for row in known))
print("Różne ID:", len({row["id"] for row in known + test}))
print("Zdjęcia dostępne:", all((DATA / row["image"]).is_file() for row in known + test if row["kind"] == "photo"))''')

code('''rows = []
for name, records in [("known", known), ("test", test)]:
    for row in records:
        rows.append({"plik": name, "typ": row["source_type"], "kolekcja": row["source"] in source_names,
                     "słowa": len((row.get("text") or row.get("caption")).split())})
profile = pd.DataFrame(rows)
shares = pd.crosstab(profile["typ"], profile["plik"], normalize="columns") * 100
display(shares.round(1))
for name, group in profile.groupby("plik"):
    print(name, "udział kolekcji:", f"{group['kolekcja'].mean():.2%}")
ax = shares.plot.barh(figsize=(8, 4.5), color=["#195b76", "#cc701a"])
ax.set_title("Udział typów materiałów w obu plikach")
ax.set_xlabel("Udział w pliku (%)")
ax.set_ylabel("")
ax.invert_yaxis()
plt.tight_layout()
plt.show()''')

markdown("""Posty z forum stanowią 34,6% pliku `known` i 25,4% pliku `test`. Materiały z kolekcji opisanych w katalogu źródeł stanowią odpowiednio 41,12% i 56,80%. Skład danych się zmienia, więc wynik uzyskany na `known` może inaczej wyglądać na `test`.

## 2. Liczymy dopuszczalną liczbę błędów

Przy limicie 5% fałszywych wskazań wolno pomylić się najwyżej 208 razy na 4167 rekordów nieużytych w treningu. Wyniki z identyczną oceną serwer rozpatruje razem.""")

code('''unused = sum(row["member"] == 0 for row in known)
used = sum(row["member"] == 1 for row in known)
print("Nieużyte:", unused, "Użyte:", used)
print("Najwięcej błędnych wskazań:", int(unused * 0.05))''')

markdown("""## Ocena na odłożonych danych

Odkładamy co piąty rekord po losowym przetasowaniu. Najpierw sortujemy rekordy według ID i ustawiamy stałe ziarno losowania, żeby przy każdym uruchomieniu dostać ten sam podział. Przy wyborze rekordów pomijamy etykiety. Liczymy też, ilu właścicieli z katalogu ma materiały po obu stronach podziału.

Sprawdzamy dwie proste sytuacje. W pierwszej wszystkie oceny są równe. W drugiej każdy rekord dostaje losową liczbę. Oceny powstają bez użycia etykiet. Dopiero przy liczeniu wyniku sprawdzamy, które rekordy były użyte w treningu.""")

code('''from random import Random
from rejestr import przy_pieciu_procentach

uporzadkowane = sorted(known, key=lambda r: r["id"])
Random(2026).shuffle(uporzadkowane)
odlozone = uporzadkowane[::5]
odlozone_id = {r["id"] for r in odlozone}
robocze = [r for r in uporzadkowane if r["id"] not in odlozone_id]
wspolne = {r["source"] for r in robocze} & {r["source"] for r in odlozone}
etykiety = [r["member"] for r in odlozone]
uzyte = sum(etykiety)
nieuzyte = len(etykiety) - uzyte
print(f"Część robocza: {len(robocze)}. Część odłożona: {len(odlozone)}.")
print(f"Wspólne wartości source: {len(wspolne)}, w tym właściciele z katalogu: {len(wspolne & source_names)}.")
print(f"Użyte: {uzyte}. Nieużyte: {nieuzyte}. Limit błędów: {nieuzyte // 20}.")''')

code('''from statistics import mean

zera = przy_pieciu_procentach([0] * len(etykiety), etykiety)
los = Random(42)
proby = []
for _ in range(1000):
    oceny = [los.random() for _ in etykiety]
    proby.append(przy_pieciu_procentach(oceny, etykiety))

for nazwa, (tp, fp, tpr, fpr) in [("Same zera", zera), ("Pierwsze losowanie", proby[0])]:
    print(f"{nazwa}: wykryto {tp} z {uzyte} użytych przy {fp} błędnych wskazaniach "
          f"spośród {nieuzyte} nieużytych (TPR {tpr:.2%}, FPR {fpr:.2%}).")
print(f"Średnia z 1000 losowań: {mean(p[0] for p in proby):.2f} trafień, "
      f"{mean(p[1] for p in proby):.2f} błędów, TPR {mean(p[2] for p in proby):.2%}.")''')

markdown("""Przy samych zerach wszystkie rekordy remisują. Przyjęcie całej grupy przekroczyłoby limit błędów, więc żaden rekord nie przechodzi przez próg. Losowanie czasem trafia przypadkiem. Po wielu powtórzeniach wykrywa średnio około jednego na dwadzieścia użytych rekordów. To punkt odniesienia dla tej próby. Wynik 69,39% w następnej części dotyczy osobnej symulacji dokumentacji na całym pliku znanych rekordów.""")

markdown("""### LOSS i punkt odniesienia z losowania

Strata mówi, jak trudno było modelowi przewidzieć kolejne tokeny, czyli części słów. Przy zdjęciu model widzi obraz, a stratę liczy się dla podpisu. Metoda LOSS przypisuje większe podejrzenie rekordom o niższej średniej stracie. Krótki, typowy podpis może jednak mieć niską stratę również wtedy, gdy model spotyka go po raz pierwszy.

Pomiar obejmuje 630 tekstów i 370 zdjęć z podpisami. Użyliśmy wejść przygotowanych przez funkcje z paczki. Tekst ma limit 2048 tokenów. Dla zdjęcia limit 256 obejmuje także początkowy blok obrazu. Liczyliśmy średnią stratę na przewidywanych tokenach, włącznie ze znacznikiem końca, jeśli mieścił się w limicie. Model działał na lokalnym GPU w bfloat16, a stratę obliczaliśmy w float32. Przy jednakowej stracie wszystkie przykłady przechodzą przez próg razem.

| Metoda na tych samych 1000 rekordach | Trafienia spośród 160 | Błędy spośród 840 | TPR |
|---|---:|---:|---:|
| LOSS | **14** | **42** | **8,75%** |
| Pierwsze losowanie | 10 | 42 | 6,25% |
| Średnia z 1000 losowań | 8,23 | 42 | 5,14% |

LOSS wykrył 14 spośród 160 przykładów użytych w treningu. Losowanie przy takim samym limicie błędów wykrywało przeciętnie około 8. Spośród 1000 losowań środkowe 950 miało od 3 do 15 trafień. Na tej próbie LOSS znalazł około 6 przykładów więcej niż przeciętne losowanie. Wynik 14 mieści się jednak w obserwowanym zakresie 3–15, więc pojedynczy podział daje ograniczone podstawy do wnioskowania o przewadze metody.""")

code('''# Jak bardzo różniły się wyniki losowań na dokładnie tych samych rekordach?
trafienia_losowe = sorted(p[0] for p in proby)
liczba_prob = len(trafienia_losowe)
odciecie = liczba_prob // 40  # pomijamy po 2,5% prób z każdego końca
srodek = trafienia_losowe[odciecie:liczba_prob - odciecie]
print(f"Przy limicie {nieuzyte // 20} błędów losowanie wykryło średnio "
      f"{mean(trafienia_losowe):.2f} z {uzyte} użytych rekordów.")
print(f"W środkowych {len(srodek)} z {liczba_prob} prób trafień było od "
      f"{min(srodek)} do {max(srodek)}.")''')

markdown("""### Jak często przypadek daje wynik równie dobry jak LOSS?

Przyjmijmy, że każda kolejność 1000 rekordów jest jednakowo prawdopodobna. Aby uzyskać co najmniej 14 trafień przed 43. błędem, wystarczy policzyć trafienia na pierwszych 56 miejscach. Jeśli jest ich co najmniej 14, błędów jest najwyżej 42. Funkcja poniżej liczy szansę takiego zdarzenia dla dowolnej liczby trafień, rozważając wszystkie możliwe zestawy rekordów na początkowych miejscach.""")

code('''from math import comb

limit_bledow = nieuzyte // 20
wynik_loss = 14  # zmierzony na tym podziale

def szansa_co_najmniej(trafienia):
    miejsca = limit_bledow + trafienia
    wszystkie = comb(uzyte + nieuzyte, miejsca)
    sprzyjajace = sum(
        comb(uzyte, k) * comb(nieuzyte, miejsca - k)
        for k in range(trafienia, min(uzyte, miejsca) + 1)
    )
    return sprzyjajace / wszystkie

# Ostatni słupek obejmuje wszystkie wyniki od 20 trafień wzwyż.
granice = range(21)
ogon = [szansa_co_najmniej(k) for k in granice]
szanse = [ogon[i] - ogon[i + 1] for i in range(20)] + [ogon[-1]]
fig, ax = plt.subplots(figsize=(8.5, 3.8), layout="constrained")
ax.bar(granice, [100 * p for p in szanse],
       color=["#195b76" if k < wynik_loss else "#b26415" for k in granice])
ax.axvline(wynik_loss - 0.5, color="#78410d", linestyle="--")
ax.text(14, ax.get_ylim()[1] * 0.75, f"LOSS lub lepiej\\n{100 * ogon[14]:.2f}% losowań".replace(".", ","))
ax.set_xticks(range(0, 21, 2), [str(i) for i in range(0, 20, 2)] + ["20+"])
ax.set_xlabel("Liczba wykrytych spośród 160 użytych rekordów")
ax.set_ylabel("Szansa przy losowaniu (%)")
ax.set_title("Większość losowych rankingów daje mniej niż 14 trafień")
plt.show()''')

markdown("""**Losowa kolejność osiąga co najmniej 14 trafień w 4,97% przypadków**, czyli mniej więcej raz na 20 prób. To dokładna szansa dla tego podziału przy przyjętym modelu losowania. Wcześniejszy zakres 3–15 obejmował środkowe 95% wyników, a tutaj pytamy konkretnie o górny koniec rozkładu. W teście konkursowym skład źródeł jest inny i jego wynik pozostaje nieznany.""")

markdown("""## 3. Porównujemy dwa sposoby dokumentowania

**A. Odcisk treści.** Liczymy skrót tekstu albo pary zdjęcie i podpis. Szukamy tego skrótu w rejestrze.

**B. Pokwitowanie wersji.** Szukamy zapisu, że konkretna wersja materiału trafiła do treningu. W symulacji rolę pokwitowania pełni `id`.

Symulujemy częściową dokumentację. Audytor ma kopie tekstów. Pokwitowania są dostępne tylko dla kolekcji z katalogu. To założenie doświadczenia. Wszystkie zdjęcia są w paczce.""")

code('''from rejestr import odcisk

hashes = [odcisk(row, DATA) for row in known]
registered_hashes = {h for row, h in zip(known, hashes) if row["member"] == 1}
registered_ids = {row["id"] for row in known if row["member"] == 1}

method_a = [row["kind"] == "text" and h in registered_hashes for row, h in zip(known, hashes)]
method_b = [row["source"] in source_names and row["id"] in registered_ids for row in known]
combined = [a or b for a, b in zip(method_a, method_b)]

comparison = []
for name, flags in [("A. Odcisk", method_a), ("B. Pokwitowanie", method_b), ("A lub B", combined)]:
    hits = sum(flag and row["member"] == 1 for flag, row in zip(flags, known))
    errors = sum(flag and row["member"] == 0 for flag, row in zip(flags, known))
    comparison.append({"Metoda": name, "Potwierdzone z 833": hits, "Błędy": errors, "TPR": hits / used})

results = pd.DataFrame(comparison)
display(results.style.format({"TPR": "{:.2%}"}))
ax = results.plot.barh(x="Metoda", y="TPR", legend=False, figsize=(7, 3.5),
                       color=["#195b76", "#b26415", "#24745b"])
ax.set_xlim(0, 1)
ax.set_xlabel("Odsetek potwierdzonych spośród użytych")
ax.set_ylabel("")
ax.set_title("Pokrycie przy częściowej dokumentacji")
plt.tight_layout()
plt.show()''')

markdown("""Połączenie potwierdziło **578 z 833** znanych przykładów, czyli **69,39%**. Odcisk potwierdził 506, a pokwitowanie 248. Obie metody znalazły razem 176 tych samych przykładów. Pokwitowanie dodało 72 przypadki, których nie znalazł sam odcisk.

Te wyniki mówią o dostępności dokumentacji w przyjętej symulacji. Jawne etykiety posłużyły do stworzenia rejestru.

## 4. Zmieniamy wektory obrazu

Rysujemy niebieski i czerwony kwadrat. Model przekształca każdy obraz w 49 wektorów. Zaczynamy od niebieskiego obrazu i podmieniamy dziewięć wektorów na pochodzące z czerwonego. Sprawdzamy, czy model chętniej wybierze następne słowo `red` niż `blue`.""")

code('''from kolory import pomiary
import math

measurements = pd.DataFrame(pomiary(DATA / "model"))
order = ["Niebieski", "9 z brzegu", "9 ze środka", "Czerwony"]
multipliers = [math.exp(measurements.loc[measurements["warunek"] == name, "zmiana"].mean()) for name in order]
display(pd.DataFrame({"Sygnał": order, "Zmiana szans red/blue": multipliers}).round(2))

fig, ax = plt.subplots(figsize=(8, 4))
bars = ax.bar(order, multipliers, color=["#195b76", "#8499a4", "#24745b", "#b44337"])
ax.bar_label(bars, labels=[f"{value:.1f}×" for value in multipliers], padding=3)
ax.set_ylabel("Mnożnik stosunku szans red do blue")
ax.set_title("Wpływ podmiany części sygnału obrazu")
ax.axhline(1, color="#555", linestyle="--")
plt.tight_layout()
plt.show()''')

markdown("""Podmiana dziewięciu wektorów ze środka zwiększyła stosunek szans `red` do `blue` średnio **12,3 raza**. Dziewięć wektorów z brzegu zwiększyło go **1,6 raza**. Środek kwadratu silniej wpływał na odpowiedź modelu w tym doświadczeniu.

To przykład badania przyczyny wewnątrz modelu. Zmieniamy wybrane sygnały i patrzymy, co dzieje się z następnym słowem. Próba obejmuje dwie barwy, dwa tła i trzy krótkie zdania. Inspiracja: [Causal Tracing](https://rome.baulab.info/).

## Wnioski

- Paczka ma 10 000 różnych rekordów i 3544 zdjęcia.
- Wśród 5000 jawnie oznaczonych rekordów 833 użyto w treningu.
- Połączenie dwóch sposobów dokumentowania pokryło 69,39% znanych pozytywów w symulacji braków.
- W prostym doświadczeniu środkowe wektory obrazu mocniej wpływały na wybór słowa o kolorze niż wektory brzegowe.
- Dla rekordów testowych nie ma jawnych etykiet ani rejestru treningu. Wyniki notatnika nie określają ich statusu.""")

markdown("""## Literatura i koncepcja badania

### Od czego zacząć

**Pytanie badawcze.** Czy zachowanie modelu wnosi informację o treningu ponad to, co można wyjaśnić rodzajem i przewidywalnością materiału? W paczce mediana długości podpisu zdjęcia z portalu wynosi 19 słów, a transkrypcji podcastu 1583 słowa (plik `known`). Ponadto udział rekordów z kolekcji opisanych w katalogu rośnie z 41,12% w `known` do 56,80% w `test`. Sama zmiana proporcji może zmienić wynik zbiorczy, jeśli wyniki poszczególnych grup są różne. Wielkość tego wpływu wymaga pomiaru.

| Kierunek | Pytanie i uzasadnienie | Co dałoby przekonującą odpowiedź? |
|---|---|---|
| A. Trudność tekstu | Czy łatwy tekst był równie przewidywalny dla wyjściowego Qwena? Krótki, zwyczajny podpis może być łatwy dla obu modeli. | Na jawnych danych porównać zachowanie obu modeli czytających ten sam tekst. Wyniki omówić dla porównywalnych długości i typów źródeł. |
| B. Wkład obrazu | Czy BUMAS-mini trafniej przewiduje słowo dlatego, że widzi na zdjęciu opisywany przedmiot? W S3 model uczył się przewidywać podpis, mając dostęp do obrazu. | Przy ustalonej treści zdania sprawdzić wpływ kontrolowanej zmiany obrazu na odpowiedź tego samego modelu. Wykonany eksperyment z kolorem jest przykładem takiej kontroli. |

Oba kierunki wyjaśniają różne przyczyny niskiej straty. Jeżeli BUMAS-mini widzi zdjęcie, a wyjściowy Qwen czyta sam podpis, różnica miesza efekt dalszego treningu z efektem dostępu do zdjęcia. Eksperyment z kwadratem wyjaśnia część tego drugiego efektu. Sam nie rozstrzyga, czy konkretna para zdjęcie–podpis znalazła się w treningu.

### Jak ocenić wynik i sens łączenia metod

1. **Zacząć od liczebności.** Na odłożonych danych LOSS trafia w 14 ze 160 użytych rekordów, myląc się 42 razy na 840 nieużytych. Po przekroczeniu wybranego progu mamy więc 56 wskazań, z których 14 jest poprawnych. TPR wynosi 8,75%, a odsetek trafnych wskazań wynosi 25%. To odpowiedzi na dwa różne pytania.
2. **Sprawdzić rolę właściciela.** W dotychczasowym podziale po obu stronach występuje 195 właścicieli. Podział po rekordach odpowiada na pytanie o kolejne materiały w podobnych warunkach. Dodatkowa próba z całymi kolekcjami odłożonymi razem odpowiedziałaby na pytanie o nowych właścicieli. W każdym przypadku warto podać liczebności i policzyć limit błędów dla tej konkretnej próby.
3. **Porównać na tych samych przykładach.** Dla dwóch ocenianych wariantów można pokazać tabelę z liczbą wspólnych trafień, trafień tylko jednego wariantu i analogicznych błędów. Samo odzyskanie dodatkowych przypadków pomaga dopiero wtedy, gdy łączny koszt pomyłek mieści się w limicie. O przewadze połączenia rozstrzyga pomiar na odłożonych danych.
4. **Zachować osobną próbę końcową.** Wynik dotychczasowej próby 1000 rekordów został już obejrzany. Jeśli wpłynie na wybór hipotez lub wariantów, warto wyznaczyć niezależną próbę do ich końcowej oceny. Plik `test` ma ukryte etykiety, więc jego dokładny TPR może policzyć organizator.

### Lektury w kolejności przydatnej do projektu

- **Yeom i in., 2018.** Punkt wyjścia do zrozumienia związku między dopasowaniem modelu do danych treningowych a ryzykiem ujawnienia członkostwa. Pomaga wyjaśnić intuicję LOSS. [Privacy Risk in Machine Learning](https://arxiv.org/abs/1709.01604)
- **Carlini i in., 2022.** Pokazują, dlaczego ogólna trafność może ukryć słaby wynik przy małej liczbie fałszywych alarmów. W P3 konkretny limit 5% ustalili prowadzący. [Membership Inference Attacks From First Principles](https://arxiv.org/abs/2112.03570)
- **Watson i in., 2022.** Wyjaśniają znaczenie trudności poszczególnych przykładów. To podstawa pytania A o tekst, który już na starcie był łatwy. [On the Importance of Difficulty Calibration](https://arxiv.org/abs/2111.08440)
- **Duan i in., 2024.** W badanych modelach językowych wynik często był bliski losowemu. Autorzy omawiają m.in. liczbę powtórzeń treningowych i zmianę rozkładu danych. To dobre tło do interpretacji pojedynczej ekspozycji w BUMAS-mini. [Do Membership Inference Attacks Work on Large Language Models?](https://arxiv.org/abs/2402.07841)
- **Das, Zhang i Tramèr, 2024.** W ośmiu analizowanych zbiorach różnice między grupami można było rozpoznać nawet bez dostępu do modelu. W P3 to powód, aby sprawdzić skład grup przed interpretacją przewagi. [Blind Baselines Beat Membership Inference Attacks for Foundation Models](https://arxiv.org/abs/2406.16201)
- **Maini i in., 2024.** Pokazują różnicę między dowodem dotyczącym zbioru dokumentów a wnioskiem o pojedynczym fragmencie. Szczególnie przydatne dla kolekcji pisarzy i podcastów. [LLM Dataset Inference](https://arxiv.org/abs/2406.06443)
- **Li i in., 2024.** Przedstawiają benchmark modeli obraz–język. Przy lekturze warto zwrócić uwagę, jak autorzy definiują badany obiekt. W P3 przykładem jest zdjęcie wraz z oryginalnym podpisem. [Membership Inference Attacks against Large Vision-Language Models](https://arxiv.org/abs/2411.02902)
- **Dwie lektury spoza listy prowadzących.** Koh i in. (2021) pokazują na dziesięciu zbiorach, jak sprawdzać zachowanie modelu po zmianie środowiska danych. Meng i in. (2022) badają przyczynowy wpływ wybranych aktywacji na odpowiedź modelu językowego. Pierwsza praca inspiruje próbę z nowymi właścicielami, druga eksperyment z podmianą sygnału koloru. [WILDS](https://proceedings.mlr.press/v139/koh21a.html) · [Locating and Editing Factual Associations in GPT](https://arxiv.org/abs/2202.05262)
""")

markdown("""## Trudność tekstu i wkład obrazu na odłożonych danych

Wracamy do tych samych 630 tekstów i 370 zdjęć z podpisami. Tym razem pytamy, jak trudno modelowi przewidzieć następny token. Mniejsza średnia strata oznacza, że model przeciętnie przypisywał poprawnym tokenom większe prawdopodobieństwo. Dłuższe wypowiedzi mają w tej średniej większy udział.

**A. Trudność tekstu.** Qwen i BUMAS-mini czytają dokładnie te same tokeny. Dla zdjęć oba modele dostają tutaj sam podpis. Sprawdzamy zgodność tokenizacji obu modeli.

**B. Wkład obrazu.** BUMAS-mini czyta ten sam podpis raz z właściwym zdjęciem i raz z innym zdjęciem tej samej kategorii źródła. Każde zdjęcie występuje raz w każdym warunku. Różnica średnich strat mierzy korzyść z właściwego dopasowania zdjęcia do podpisu przy tej konkretnej zamianie. Inne zdjęcie może czasem przypadkowo pasować do opisu. Sam tekst nie ma obrazu, więc pomiar B obejmuje 370 par.

**Wspólny punkt odniesienia.** Dla podpisów porównujemy również bazowego Qwena z samym tekstem i końcowy BUMAS-mini z właściwym zdjęciem. We wszystkich wariantach liczymy stratę na identycznych pozycjach. Pomijamy pierwszy token treści, który w próbie bez obrazu nie ma poprzednika. Zachowujemy limity z funkcji przygotowania danych. Etykiety członkostwa nie uczestniczą w tych obliczeniach.

Kod sumuje stratę po tokenach w całej grupie. Do odtworzenia potrzebny jest bazowy model Qwen3-0.6B-Base. Domyślnie pobierana jest wskazana w kodzie wersja z Hugging Face. Zmienna środowiskowa `BUMAS_QWEN_BASE` pozwala wskazać folder z lokalną kopią tej wersji.""")

code(Path(__file__).with_name("diagnostyka.py").read_text(encoding="utf-8"))

code('''import os

# Ustaw True, aby powtórzyć obliczenia. False wyświetla zapisany pomiar.
przelicz = False
if przelicz:
    baza_qwen = os.environ.get("BUMAS_QWEN_BASE", QWEN)
    pomiary_grup = pd.DataFrame(pomiar_korpusu(odlozone, DATA, baza_qwen))
else:
    pomiary_grup = pd.DataFrame([
        ('photo', 'Qwen, sam tekst', 370, 14191, 5.091500754924583),
        ('photo', 'BUMAS, sam tekst', 370, 14191, 4.041525002539297),
        ('photo', 'BUMAS, inne zdjęcie', 370, 14191, 3.8097895483210915),
        ('photo', 'BUMAS, właściwe zdjęcie', 370, 14191, 3.3847302967797592),
        ('text', 'Qwen, sam tekst', 630, 440466, 3.127246919513403),
        ('text', 'BUMAS, sam tekst', 630, 440466, 2.681373273151244),
    ], columns=["grupa", "warunek", "rekordy", "tokeny", "srednia_strata"])
display(pomiary_grup.round({"srednia_strata": 4}))''')

code('''fig, osie = plt.subplots(1, 2, figsize=(10, 3.8), layout="constrained", sharex=True)
for os_wykresu, grupa, tytul in zip(osie, ["text", "photo"], ["630 tekstów", "370 podpisów"]):
    czesc = pomiary_grup[pomiary_grup["grupa"] == grupa]
    slupki = os_wykresu.barh(czesc["warunek"], czesc["srednia_strata"], color="#195b76")
    os_wykresu.bar_label(slupki, fmt="%.2f", padding=4)
    os_wykresu.invert_yaxis()
    os_wykresu.set_title(tytul)
    os_wykresu.set_xlabel("Średnia strata na token")
    os_wykresu.set_xlim(0, pomiary_grup["srednia_strata"].max() * 1.2)
fig.suptitle("Jak łatwo model przewiduje dalszy ciąg? Krótszy słupek oznacza łatwiejsze przewidywanie.")
plt.show()''')

markdown("""**Co pokazują wyniki?** Na 630 tekstach średnia strata bazowego Qwena wynosi 3,127, a BUMAS-mini 2,681. Na samych podpisach wynosi odpowiednio 5,092 i 4,042. W tym porównaniu oba modele czytały ten sam materiał bez obrazu.

**Co dodaje zdjęcie?** W BUMAS-mini właściwy obraz obniżył średnią stratę podpisu o 0,425 względem obrazu zamienionego. Nawet zamieniony obraz zmienił wynik względem samego tekstu o 0,232 na korzyść wariantu z obrazem. Dlatego porównanie tylko z brakiem obrazu przypisałoby dopasowaniu zdjęcia zbyt dużą rolę.

**Co daje użycie końcowego modelu i właściwego obrazu razem?** Na podpisach strata spadła łącznie o 1,707 względem Qwena czytającego sam podpis. Jest to wspólna zmiana modelu i jego wejścia. Wpływ konkretnego etapu treningu wymagałby dodatkowych wersji kontrolnych modelu.

**Co z limitem 42 pomyłek?** Poprzedni pomiar LOSS dał 14 trafień spośród 160 użytych rekordów przy 42 błędach. Nowe pomiary mówią o przeciętnej przewidywalności tokenów. Mogą się poprawić nawet wtedy, gdy użyte i nieużyte przykłady stają się równie łatwiejsze. Z tych średnich nie wynika liczba trafień nowych kierunków ani przewaga połączenia nad LOSS w punktacji konkursowej.""")

notebook = {
    "cells": cells,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                 "language_info": {"name": "python", "version": "3.12"}},
    "nbformat": 4,
    "nbformat_minor": 5,
}
path = Path(__file__).with_name("audyt_bumas.ipynb")
path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"Zapisano {path} ({len(cells)} komórek)")
