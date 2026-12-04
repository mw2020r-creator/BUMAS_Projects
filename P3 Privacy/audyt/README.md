# Audyt danych BUMAS-mini

Projekt ma dwie części doświadczalne. Pierwsza odpowiada na pytanie „ile da się potwierdzić, jeśli zachowano część dokumentacji treningu?”. Druga sprawdza na rzeczywistych wagach, czy zmiana sygnału obrazu wpływa na następne słowo modelu. **Paczka nie zawiera dziennika treningu.** Wyniki pierwszej części pochodzą z symulacji na jawnych etykietach. Projekt nie wyznacza rankingu prywatnego członkostwa dla `test.jsonl`.

## 1. Co wynika z materiałów

| Cecha | `known` | `test` |
|---|---:|---:|
| Wszystkie rekordy | 5000 | 5000 |
| Sam tekst | 3186 | 3270 |
| Zdjęcie z podpisem | 1814 | 1730 |
| Rekordy z kolekcji opisanych w `sources.csv` | 2056 (41,12%) | 2840 (56,80%) |
| Jawna etykieta „użyty w treningu” | 833 | brak etykiet |

Sprawdzono wszystkie identyfikatory, wskazane pliki zdjęć, niepuste treści i zgodność liczebności dla 220 kolekcji z katalogiem źródeł. W obu plikach łącznie jest 10 000 różnych ID. Przykładowy CSV zawiera każde testowe ID dokładnie raz.

Podpis zdjęcia z portalu ma w `known` medianę 19 słów, a transkrypcja podcastu 1583. To ważne przy czytaniu wyniku modelu. Krótki, typowy podpis może być łatwy do przewidzenia również przy pierwszym spotkaniu. Z kolei zmiana udziału kolekcji między plikami sprawia, że wyniku uzyskanego dla `known` nie można automatycznie przenieść na test.

![Porównanie udziałów sześciu typów źródeł w known i test](wyniki/sklad.png)

Pierwszy schemat z polecenia pokazuje, co trenowano. W S1 model językowy przewidywał dalszy ciąg tekstu. W S2 uczyło się połączenie obrazu z językiem. W S3 uczyły się zarówno to połączenie, jak i model językowy. Przy przykładzie zdjęciowym uczono przewidywania podpisu. Kod z paczki potwierdza, że 49 wektorów obrazu trafia do modelu przed podpisem. Publiczny Qwen jest modelem tekstowym. Jeśli BUMAS-mini widzi zdjęcie, a Qwen czyta jedynie podpis, różnica ich odpowiedzi może wynikać z dostępu do obrazu. To uzasadnia sprawdzenie wpływu samego obrazu wewnątrz BUMAS-mini.

Drugi schemat pokazuje, jak czytać ocenę portalu. W `known` jest 4167 negatywów. **208 błędnych wskazań jeszcze mieści się w limicie 5%, a 209 już go przekracza.** Wynik to odsetek spośród 833 pozytywów wykryty przed przekroczeniem limitu. Identyczne oceny przechodzą przez próg razem. Sprawdziliśmy dwie kontrole na `known`. Same zera dały wynik 0%. Jedno losowanie z ustalonym ziarnem dało 47 trafień i 208 błędów, czyli TPR 5,64%.

## 2. Dwie metody sprawdzania dokumentacji

**A. Odcisk treści.** Audytor liczy SHA-256 dostarczonego materiału i szuka tego samego odcisku w rejestrze wykorzystanych przykładów. Dla zdjęcia jeden odcisk obejmuje bajty pliku oraz dokładny podpis. Ta metoda działa także po zmianie nazwy pliku. Edycja treści lub ponowna kompresja zdjęcia zmienia odcisk.

**B. Pokwitowanie wersji.** Audytor porównuje identyfikator wersji wskazany na pokwitowaniu z wpisem w rejestrze. W rzeczywistym procesie wymaga to wiarygodnego rejestru z etapu przetwarzania przykładów i identyfikatora przypisanego do konkretnej wersji. W symulacji tę rolę pełni pole `id`. Samo ID z pliku konkursowego nie poświadcza użycia.

**Próba porównawcza.** Najpierw z 833 jawnych pozytywów utworzyliśmy przykładowy rejestr. Następnie sprawdziliśmy wszystkie 5000 rekordów `known` w dwóch warunkach. Przy pełnej dokumentacji obie metody odnalazły wszystkie 833 wpisy. W drugiej próbie założyliśmy, że podczas kontroli audytor ma dostęp do treści tekstów, a do pokwitowań jedynie w przypadku kolekcji z katalogu. Brak kopii zdjęć na tym etapie to założenie doświadczenia. Wszystkie zdjęcia rzeczywiście znajdują się w paczce.

| Częściowa dokumentacja | Potwierdzone spośród 833 | Fałszywe wskazania spośród 4167 | TPR przy limicie 5% FPR |
|---|---:|---:|---:|
| A. Odcisk treści | 506 | 0 | 60,74% |
| B. Pokwitowanie wersji | 248 | 0 | 29,77% |
| A lub B | 578 | 0 | 69,39% |

![Porównanie pokrycia dokumentacji dla dwóch metod i ich połączenia](wyniki/potwierdzenia.png)

**Dlaczego połączenie pomogło?** Obie metody odnalazły te same 176 przypadków. Sam odcisk potwierdził dodatkowo 330, a samo pokwitowanie kolejne 72. W ten sposób otrzymujemy 176 + 330 + 72 = 578 różnych potwierdzeń. Dla pozostałych 255 znanych pozytywów brakuje obu dostępnych form dowodu.

**Jak czytać 69,39%?** To pokrycie dowodów w zadanym scenariuszu braków. Jawne etykiety posłużyły do wytworzenia rejestru, więc doświadczenie nie mierzy trafności odgadywania członkostwa ani wyniku konkursowego. Przy innym sposobie przechowywania dokumentacji wynik się zmieni.

## 3. Eksperyment mechanistyczny na rzeczywistym modelu

1. Rysujemy niebieski kwadrat na szarym tle i drugi obraz z czerwonym kwadratem dokładnie w tym samym miejscu.
2. Uruchamiamy część wizyjną modelu. Każdy obraz daje siatkę 7 × 7, czyli 49 wektorów. To aktywacje, które następnie czyta część językowa.
3. Zaczynamy od wektorów niebieskiej planszy. W jednej próbie podmieniamy 9 wektorów ze środka, gdzie leży kwadrat. W drugiej podmieniamy 9 wektorów z brzegu. Osobno sprawdzamy obie oryginalne plansze.
4. Porównujemy szanse dwóch następnych słów w tym samym zdaniu, np. *The square is …*. Powtarzamy próbę dla trzech początków zdań i dwóch odcieni tła. Niczego nie dotrenowujemy.

| Sygnał podany do części językowej | Ile razy zmienił się stosunek szans „red” do „blue”? |
|---|---:|
| Cała niebieska plansza | 1,0× (punkt odniesienia) |
| 9 pozycji z brzegu zamieniono na czerwone odpowiedniki | 1,6× |
| 9 pozycji ze środka zamieniono na czerwone odpowiedniki | 12,3× |
| Cała czerwona plansza | 14,7× |

![Siatki podmienianych pozycji i zmiana preferencji słowa red względem blue](wyniki/kolory.png)

Każda szara kropka to jeden opis i odcień tła. Romb pokazuje średnią geometryczną sześciu mnożników. Wartość 12,3× oznacza, że stosunek prawdopodobieństwa słowa „red” do prawdopodobieństwa „blue” wzrósł przeciętnie 12,3 razy. W każdej z sześciu prób po podmianie środka model przeszedł od preferowania „blue” do preferowania „red”.

To bezpośrednia ingerencja w obliczenia modelu, zwana *activation patching*. Przy tych planszach pozwala umiejscowić sygnał koloru w wektorach przekazywanych do modelu językowego. Enkoder wcześniej miesza informacje z wielu miejsc obrazu, więc również pozycje brzegowe mogą przenosić część sygnału. Eksperyment dotyczy dwóch kolorów, jednej pozycji kwadratu i trzech zdań. Nie określa, które zdjęcia wykorzystano podczas treningu. Inspiracją była metoda przywracania wybranych aktywacji opisana przez Menga i współautorów. [Opis doświadczeń autorów](https://rome.baulab.info/)

## Uruchomienie

Polecenia wykonaj z folderu zawierającego obok siebie `audyt/` i `p3_student/`. Pierwsze dwa skrypty potrzebują Pythona 3.10+ i Matplotlib. Do doświadczenia z modelem wykorzystano Pythona 3.12, PyTorch oraz wersję Transformers zapisaną w konfiguracji wag. Całość uruchomiono lokalnie na CPU.

```bash
python -m pip install matplotlib
python audyt/profil.py
python audyt/rejestr.py
```

```bash
python -m pip install 'torch>=2.6,<3' 'transformers==5.23.0' Pillow numpy
python audyt/kolory.py
```

Skrypty zapisują zbiorcze CSV i wykresy PNG w `audyt/wyniki/`. W Colabie można wykonać te same polecenia z `!` na początku po przejściu do folderu projektu. Skrypt mechanistyczny wybierze GPU CUDA obsługujące bfloat16, jeśli jest dostępne. Wagi czyta z lokalnego folderu `p3_student/model/`.

Poniższe polecenie sprawdza nagłówek, zgodność ID i skończoność wszystkich liczb w gotowym zgłoszeniu.

```bash
python audyt/profil.py --sprawdz-csv p3_student/sample_submission.csv
```
