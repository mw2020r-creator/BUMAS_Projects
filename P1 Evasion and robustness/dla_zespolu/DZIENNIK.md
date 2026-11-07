# Dziennik eksperymentów P1

Wszystkie liczby z danych treningowych. „Walidacja” = 1000 obrazków odłożonych losowo (`cache/val_idx.npy`, seed 0), nieużywanych do uczenia.
Skrypty w `skrypty/` (wspólne funkcje w `common.py`), dane pośrednie w `cache/`, surowe wyjścia w `logi/`.

## Środowisko
- MacBook, Apple M5, PyTorch 2.15 na MPS, `.venv` w folderze projektu.
- Szybkość ResNet-18 (64×64): ok. 330–500 obrazków/s w fp32, ok. 500/s w fp16. Wyniki fp16 zgodne z fp32 w 99,6% (argmax).

## 1. Zachowanie modelu (`explore1.py`, cały trening)
| | wartość |
|---|---|
| obrazki z łatką: model podaje prawdziwą klasę | 0% |
| atak z celem: model podaje klasę docelową | 100% |
| prawdziwa klasa jest 2. w rankingu (obrazki z łatką) | 88% |

Margines logitów (top1 − top2), percentyle 5 / 25 / 50 / 75 / 95:
| rodzaj | margines | max prawd. (mediana) |
|---|---|---|
| ADV (łatka) | 0,04 / 0,20 / 0,47 / 0,91 / 2,16 | 0,42 |
| DECOY (same wabiki) | 0,97 / 2,70 / 4,37 / 6,00 / 8,44 | 0,91 |
| CLEAN | 1,15 / 2,61 / 4,11 / 5,57 / 7,87 | 0,88 |

Wniosek: minimalne ε ⇒ zaatakowany obrazek leży tuż za granicą decyzji. Margines prawie rozstrzyga „czy jest łatka”.

## 2. Siła szumu (high-pass) w prostokątach (1500 obrazków)
Stosunek mediany |x − blur3(x)| w prostokącie do mediany całego obrazka, percentyle 10 / 50 / 90:
- łatki: 0,80 / 1,32 / 2,50 (58% > 1,2)
- wabiki: 0,77 / 1,26 / 2,42 (55% > 1,2)

Wniosek: sam szum nie odróżnia łatki od wabika.

## 3. Mapy pierwszego rzędu (`explore2.py`, 1200 obrazków ADV)
Ramka = prostokąt o dozwolonych wymiarach z największą sumą mapy (obraz całkowy).
| mapa | średnie IoU | IoU>0,5 | IoU=0 |
|---|---|---|---|
| g·(x − blur3) | 0,273 | 0,228 | 0,252 |
| g·(x − blur5) | 0,258 | 0,205 | 0,273 |
| g·(x − median3) | 0,277 | 0,217 | 0,259 |
| \|g\| | 0,148 | 0,070 | 0,336 |
| g·x | 0,120 | 0,050 | 0,469 |

(g = gradient marginesu top1−top2 względem wejścia.)

## 4. „Naprawa” prostokąta (`explore3.py`, 800 ADV / 800 wabików / 800 losowych)
Zastąp wnętrze prostokąta wersją przefiltrowaną. „Flip” = zmiana top-1; „spadek” = mediana spadku log p(klasa przewidziana).
| naprawa | flip łatka | flip wabik | flip losowy | spadek łatka | spadek wabik | spadek losowy |
|---|---|---|---|---|---|---|
| blur3 | 0,945 | 0,222 | 0,586 | 2,14 | 0,02 | 0,43 |
| blur5 | 0,951 | 0,304 | 0,665 | 2,77 | 0,06 | 0,74 |
| median3 | 0,931 | 0,188 | 0,535 | 1,73 | 0,01 | 0,31 |
| median5 | 0,949 | 0,255 | 0,644 | 2,48 | 0,05 | 0,60 |
| średni kolor | 0,954 | 0,395 | 0,734 | 3,08 | 0,31 | 1,29 |
| szum 8/255 | 0,820 | 0,149 | 0,424 | 0,59 | 0,01 | 0,14 |

Wniosek: naprawa łatki wyraźnie obniża pewność złej klasy, naprawa wabika prawie nic nie zmienia.

## 5. Integrated gradients z rozmytą bazą (`explore4.py`, 600 ADV)
| baza | kroki | cel | średnie IoU | IoU>0,5 | IoU=0 |
|---|---|---|---|---|---|
| blur3 | 8 | log p | 0,364 | 0,355 | 0,188 |
| blur5 | 8 | log p | 0,324 | 0,288 | 0,180 |
| median3 | 8 | log p | **0,386** | 0,395 | 0,145 |
| blur3 | 16 | log p | 0,368 | 0,372 | 0,190 |
| blur3 | 8 | logit | 0,325 | 0,305 | 0,215 |

## 6. Mapa occlusion (`explore5.py`, 400 ADV)
Okno naprawiane medianą, mapa = średni spadek log p z okien pokrywających piksel.
| naprawa | okno / krok | forwardów na obrazek | średnie IoU | IoU>0,5 | IoU=0 |
|---|---|---|---|---|---|
| median3 | 16 / 8 | 49 | 0,427 | 0,500 | 0,152 |
| median3 | 12 / 4 | 196 | 0,428 | 0,500 | 0,163 |
| median3 | 16 / 4 | 169 | 0,433 | 0,512 | 0,168 |
| blur3 | 16 / 8 | 49 | 0,425 | 0,480 | 0,142 |

Odejmowanie mediany mapy nic nie zmienia. Wybrano 16/8 (najtańsze).

## 7. Usuwanie i zachowanie wokół prawdziwej ramki (`explore6.py`, 600 ADV, naprawa median3)
log p(klasa przewidziana), mediana. Oryginał: −0,89, cały obraz naprawiony: −3,29.
| ramka | zachowaj tylko ramkę | usuń ramkę |
|---|---|---|
| GT − 4 px | −2,64 | −1,80 |
| GT − 2 px | −2,15 | −2,34 |
| GT − 1 px | −1,91 | −2,60 |
| **GT** | −1,61 | **−2,98** |
| GT + 2 px | −1,34 | −3,02 |
| GT + 4 px | −1,20 | −3,01 |
| GT przesunięta o 4 px | −1,83 | −2,60 |
| wabik | −3,26 | −1,01 |

Wniosek: usuwanie nasyca się dokładnie na prawdziwej ramce, ale różnice przy krawędziach są małe względem szumu.

## 8. Lokalne dopasowanie krawędzi modelem (`refine1.py`, 300 ADV z walidacji)
Wynik = spadek log p po usunięciu ramki − λ·pole; ruchy krawędzi ±1/2/4 px, 4 rundy.
| λ | start z occlusion (0,429) | start z GT ± 4 px (0,679) |
|---|---|---|
| 0 | 0,450 | 0,631 |
| 0,001 | 0,460 | 0,637 |
| 0,002 | 0,463 | 0,635 |
| 0,004 | 0,441 | 0,614 |

Wniosek: model nie wyznacza krawędzi. Start z niemal prawdziwej ramki się pogarsza.

## 9. Sieć wykrywająca szum bez modelu (`seg1.py`, `seg_eval.py`)
Mała sieć (8 warstw konwolucji dylatowanych, BatchNorm) na residuum x − median3(x), cel = wszystkie prostokąty (łatki + wabiki), 30 epok.
- Pikselowe IoU na walidacji: ok. 0,28 (niestabilne między epokami).
- Ramka top-1 na obrazkach ADV: IoU 0,231; najlepsza z 2 / 3 / 4 kandydatów (wyrocznia): 0,384 / 0,443 / 0,470.

Wniosek: słaby szum 2–4/255 po JPEG trudno wykryć samym przetwarzaniem obrazu.

## 10. Fuzja: sieć na obrazku, residuum i mapach z modelu (`maps.py`, `fuse.py`, `fuse2.py`, `select.py`, `decide.py`)
Mapy dla całego treningu i testu: `cache/maps_train.pt`, `cache/maps_test.pt` (occlusion 16/8 median3, IG median3 8 kroków, logity), `cache/occlm_*.pt` (occlusion liczona na marginesie).
- fuseA: wyjście = maska łatki. fuseB: dwa wyjścia (dowolny zaszumiony prostokąt / łatka); wejście x, residuum, occlusion, IG.

Wyniki na walidacji (1000 obrazków), wynik = metryka serwera:
| reguła | fuseA | fuseB |
|---|---|---|
| zawsze ramka | 0,4021 | 0,4029 |
| wyrocznia obecności (ramka tylko gdy jest łatka) | 0,6031 | 0,6039 |
| próg marginesu (t = 2,40) | 0,5452 | 0,5461 |
| próg max prawd. z sieci | 0,5061 | 0,5098 |
| **regresja logistyczna (log margines, max prawd. z sieci), 5-krotna CV** | **0,5760** | **0,5807** |
| średnie IoU ramki na ADV | 0,503 | 0,504 |

Na obrazkach z łatką margines < 1,5 ma 88% z nich, a wśród pozostałych 9%.

Wybór spośród kandydatów fuseB (2 z głowy „łatka” + 3 z głowy „zaszumione”):
| kryterium | IoU na ADV |
|---|---|
| wyrocznia (najlepszy kandydat) | 0,569 |
| top-1 głowy „łatka” | 0,504 |
| spadek log p po usunięciu | 0,494 |
| średnie prawd. łatki w ramce | 0,504 |
| spadek + 2·prawd. | 0,512 |
| spadek + 4·prawd. | 0,513 |
| spadek · prawd. | 0,508 |

Uwaga: poprzednia sesja uruchomiła też `explore7.py`, `explore8.py`, `explore9.py`, `diag.py`, `diag2.py` (warianty map occlusion, analiza błędów wg ataku i ε), ale ich wyniki się nie zachowały. Do ponownego uruchomienia w razie potrzeby.

## Stan na teraz
- Najlepszy wynik walidacyjny: **≈ 0,58** (fuseB + regresja logistyczna).
- Wąskie gardło: dokładność ramki (IoU 0,50), a nie decyzja „czy jest łatka” (wyrocznia daje tylko +0,02).

## 11. Analiza błędów fuseA wg ataku i ε (`diag.py`, walidacja, log: `logi/diag_fuseA.txt`)
Na obrazkach ADV: IoU>0,7 w 27,9%, 0<IoU<0,3 w 12,4%, IoU=0 w 11,3%. Tylko 8,9% z trafień IoU=0 leży na wabiku, więc błędy to głównie „nie znalazł”, a nie „pomylił z wabikiem”.
| atak | fuseA | sama occlusion | n |
|---|---|---|---|
| cw_l2_u | 0,575 | 0,485 | 214 |
| mifgsm_linf_u | **0,320** | 0,301 | 193 |
| pgd_linf_t | 0,607 | 0,519 | 203 |
| pgd_linf_u | 0,499 | 0,428 | 189 |

| ε (/255) | fuseA | occlusion | n |
|---|---|---|---|
| [0,4) | 0,287 | 0,255 | 111 |
| [4,8) | 0,395 | 0,369 | 175 |
| [8,12) | 0,548 | 0,485 | 174 |
| [12,17) | 0,600 | 0,503 | 197 |
| [17,21) | 0,617 | 0,507 | 142 |

## 12. Test-time augmentation i próg wycinania ramki (`tta.py`, fuseB, log: `logi/tta_fuseB.txt`)
IoU na ADV (walidacja):
| próg | bez TTA | TTA ×8 (obroty + odbicia) |
|---|---|---|
| 0,3 | 0,511 | 0,519 |
| 0,4 | 0,511 | **0,520** |
| 0,5 | 0,504 | 0,514 |
| 0,6 | 0,495 | 0,503 |

## 13. Siła sygnału z naprawy wg ataku (`explore8.py`, 300 obrazków na atak, log: `logi/explore8.txt`)
| atak | log p(przewidziana) | spadek po usunięciu GT | flip | spadek po naprawie całości | occlusion w GT / poza | mediana ε |
|---|---|---|---|---|---|---|
| cw_l2_u | −0,76 | 2,11 | 0,93 | 2,41 | 0,793 / 0,098 | 9,3 |
| mifgsm_linf_u | −1,52 | **0,94** | 0,91 | 1,50 | **0,293** / 0,065 | 12,0 |
| pgd_linf_t | −0,67 | 2,30 | 0,95 | 2,64 | 0,876 / 0,110 | 8,0 |
| pgd_linf_u | −1,07 | 2,09 | 0,95 | 2,24 | 0,681 / 0,097 | 8,0 |

Wniosek: przy ataku bez celu (szczególnie MI-FGSM) przewidziana klasa jest „przypadkowa” i słaba, więc spadek jej log p to słaby sygnał.

## 14. Co mierzyć w mapie occlusion (`explore9.py`, 150 obrazków walidacyjnych na atak, log: `logi/explore9.txt`)
Średnie IoU ramki z mapy:
| wynik okna | cw | mifgsm | pgd_t | pgd_u | średnio |
|---|---|---|---|---|---|
| spadek log p(przewidziana) | 0,491 | 0,302 | 0,505 | 0,426 | 0,431 |
| **spadek marginesu (top1 − reszta)** | 0,500 | **0,392** | 0,515 | **0,487** | **0,474** |
| wzrost log p klasy po naprawie całości | 0,444 | 0,290 | 0,451 | 0,398 | 0,396 |
| wzrost log p 2. klasy | 0,498 | 0,348 | 0,496 | 0,415 | 0,439 |
| zmiana rozkładu (TV) | 0,482 | 0,307 | 0,470 | 0,428 | 0,422 |

Wniosek: lepiej liczyć occlusion na marginesie. Mapy na marginesie są w `cache/occlm_train.pt`, `cache/occlm_test.pt` (`maps2.py`).

## 15. Fuzja v3 z kanałem occlusion-na-marginesie (`fuse3.py`, log: `logi/fuseC.txt`)
fuseC: wejście x, residuum, occl, **occlm**, IG; 2 wyjścia; szerokość 48; 30 epok; TTA ×8; próg 0,4.
- IoU ramki na ADV (walidacja): **0,583** (fuseB z TTA: 0,520).
- Uwaga: epoki 0–5 trwały 600–5000 s, bo komputer usypiał. Dalsze treningi z `caffeinate`.

## 16. Pełny wynik walidacyjny fuseC (`decide2.py`, log: `logi/decide2_fuseC.txt`)
Ramka = najlepszy prostokąt na (P_łatka − 0,4) z TTA ×8. Decyzja: wysyłamy ramkę, gdy p > próg.
| reguła | wynik |
|---|---|
| zawsze ramka | 0,4662 |
| wyrocznia obecności | 0,6672 |
| próg samego marginesu (t = 2,40) | 0,6077 |
| LR(log margines), CV | 0,6067 |
| **LR(log margines, logit śr. prawd. łatki w ramce), CV, p > 0,72** | **0,6421** |

## 17. Skrypt końcowy `rozwiazanie.py`: zgodność map (`check_maps.py`, log: `logi/check_maps.txt`)
Funkcje `occlusion_map` i `integrated_gradients` z `rozwiazanie.py` dają na 100 obrazkach mapy identyczne (różnica 0,0) z cache eksperymentów. Obrazki z PNG są identyczne z `train.npy`. Dlatego `cache/mapy_{train,test}.pt` złożono z `occlm_*.pt` i `maps_*.pt['ig']`.

## 18. Ablacja wejść sieci (`fuse3.py` + `decide2.py`, 30 epok, szer. 48, TTA ×8, log: `logi/ablacja.txt`)
| wariant | wejście | IoU na ADV | wynik walidacyjny (LR, CV) |
|---|---|---|---|
| fuseC | x, residuum, occl(log p), occl(margines), IG | 0,583 | 0,6421 |
| fuseE | x, residuum, occl(margines), IG | 0,582 | 0,6402 |
| fuseD | x, residuum, occl(margines) | 0,561 | 0,6275 |
| **fuseF** | **residuum, occl(margines), IG** | 0,581 | 0,6395 |

Wniosek: occlusion na log p i sam obrazek nic nie dodają (różnice ≤ 0,003, w granicach szumu). IG daje ok. +0,013.
Do `rozwiazanie.py` wybrano fuseF (najprostsze wejście: szum + dwie mapy z modelu).

## 19. Pierwsze pełne uruchomienie `rozwiazanie.py` (log: `logi/rozwiazanie_run1.txt`)
Wejście sieci jak fuseF (residuum, occlusion na marginesie, IG), 30 epok, TTA ×8, ramka z P − 0,4, decyzja z LR (log margines, logit śr. prawd. łatki w ramce).
- Walidacja: IoU ramki na obrazkach z łatką **0,575**, wynik **0,6357** (ramka gdy p > 0,62). Próg i wagi LR dobrane na tej samej walidacji, więc wynik może być lekko zawyżony; wersja z CV w ablacji dała 0,6395.
- `zgloszenie.csv`: 3879 ramek, 1121 odpowiedzi 0,0,0,0. Przechodzi te same testy formatu co portal.
- Czas: ok. 10 min (mapy z cache).

## 20. Test różni się od treningu położeniem łatek (`test_shift.py`, logi: `logi/test_shift.txt`, `logi/test_shift_occl.txt`)
- Margines modelu i siła szumu: test ≈ trening (np. margines < 1,5: 73,3% vs 72,4%; mediana |residuum| 6,32 vs 6,24 /255).
- Przewidziane ramki w teście: 68% ma y_min < 32, a 1272 leżą całe w górnej połowie. W treningu żadna łatka nie zaczyna się powyżej y = 32.
- Potwierdzenie z samego modelu: wśród obrazków z marginesem < 1,5 szczyt mapy occlusion leży w górnej połowie w 52,4% przypadków w teście, a tylko w 12% w treningu (tam to błędy).
- Wniosek: w teście łatki są w całym obrazku. Uczenie sieci z obrotami o 90° i odbiciami było konieczne, a każdy prior „dolna połowa” by zaszkodził. Walidacja na treningu nie sprawdza tej części testu, więc wynik na tablicy może być niższy niż 0,636.

## 21. Douczenie sieci na wszystkich 5000 obrazkach (log: `logi/rozwiazanie_run2.txt`, `logi/compare_v1_v2.txt`)
`rozwiazanie.py` po walidacji uczy drugą sieć od nowa na całym treningu (te same 30 epok) i nią przewiduje test. Wagi regresji i próg (p > 0,62) zostają z walidacji.
- Walidacja (sieć z 4000 obrazków) odtworzyła się co do cyfry: IoU 0,575, wynik 0,6357.
- Wersja 2 zgłoszenia: 3868 ramek, 1132 zera (wersja 1: 3879 / 1121).
- Zgodność v1 i v2: ta sama decyzja ramka/zera w 97,6% obrazków. Gdzie obie wysyłają ramkę (3813): średnie IoU między nimi 0,794, IoU > 0,7 w 78,5%, IoU = 0 w 1,9%.
- Jakości v2 nie da się zmierzyć lokalnie, bo sieć widziała już walidację. Spodziewany zysk jest mały: 25% więcej danych.
- Zachowane pliki: `zgloszenie_v1_siec4000.csv`, `zgloszenie_v2_siec5000.csv`, `cache/siec_v1_4000.pt`, `cache/siec_final_5000.pt`. W `zgloszenie.csv` w katalogu projektu jest teraz v2.

## 22. Audyt i nowy protokół oceny (`audyt_rozwiazania.py`, `eval_val.py`, logi: `logi/audyt_rozwiazania.json`, `logi/eval_fuseF.txt`)
Zalecenia z zewnętrznego audytu. Od teraz każdy wariant oceniam tak samo: regresja logistyczna **i próg** dopasowane na 4 foldach walidacji, punkty liczone na 5. foldzie („held-out”). Wcześniejsze wyniki wybierały próg na całej walidacji, więc były lekko zawyżone. Ta walidacja była już wielokrotnie używana do wyboru wariantów, więc wszystkie liczby traktuję jako porównawcze, a nie jako prognozę wyniku na teście.

Wybór ramki z mapy P (fuseF, 1000 obrazków walidacyjnych):
| reguła | IoU na ADV | wynik held-out | wyrocznia obecności |
|---|---|---|---|
| suma(P) − 0,4·pole (dotychczas) | 0,5807 | 0,6357 | 0,6650 |
| **soft IoU = ΣB P / (\|B\| + ΣP − ΣB P)** | **0,5935** | **0,6483** | 0,6752 |
| suma log-szans | 0,5744 | 0,6298 | 0,6600 |

Bootstrap 95% dla różnicy soft IoU − obecna: [+0,009; +0,017]. Ten sam kierunek na fuseC (0,5835 → 0,5955) i fuseE (0,5819 → 0,5925).
IoU (soft IoU) wg ataku: cw 0,631, mifgsm 0,504, pgd_t 0,630, pgd_u 0,603; wg ε: [0,4) 0,353, [4,8) 0,479, [8,12) 0,632, [12,17) 0,703, [17,21) 0,723.

## 23. Eksperymenty z zaleceń audytu, każdy osobno względem fuseF (`fuse4.py`, `eval_val.py`, `ig_margin.py`; logi: `logi/eksperymenty_v4.txt`, `logi/train_fuse{G,H,I}.txt`, `logi/eval_fuse*.json`)
Wszystkie: 30 epok, szer. 48, seed 0, TTA ×8, wynik held-out (LR i próg poza ocenianym foldem).
| wariant | zmiana | IoU (obecna reguła) | wynik held-out (obecna) | IoU (soft IoU) | wynik held-out (soft IoU) |
|---|---|---|---|---|---|
| fuseF | punkt odniesienia | 0,5807 | 0,6357 | 0,5935 | 0,6483 |
| fuseG | + losowe przesunięcia (bez cięcia prostokątów) | 0,5676 | 0,6244 | 0,5805 | 0,6372 |
| fuseH | + Dice (λ = 0,5) na masce łatki | 0,5999 | **0,6578** | 0,6019 | 0,6565 |
| fuseI | IG liczone na marginesie zamiast log p | 0,5955 | 0,6508 | **0,6085** | **0,6602** |

- Przesunięcia obniżają wynik walidacyjny, ale walidacja ma łatki tylko w dolnej połowie, więc nie mierzy korzyści dla testu. Sieć jest w pełni konwolucyjna (bez informacji o położeniu poza brzegami), więc obroty i odbicia powinny wystarczyć.
- Dice wyostrza maski. Wtedy obie reguły wyboru ramki dają to samo.
- Mapy IG na marginesie: `cache/igm_{train,test}.pt` (ok. 160 s na zbiór).

## 24. Połączenie zmian (`fuse4.py`, log: `logi/eksperymenty_v5.txt`)
| wariant | zmiany | IoU (soft IoU) | wynik held-out (soft IoU) |
|---|---|---|---|
| fuseF | punkt odniesienia | 0,5935 | 0,6483 |
| **fuseJ** | **IG na marginesie + Dice 0,5** | **0,6131** | **0,6696** |
| fuseK | fuseJ + przesunięcia | 0,5985 | 0,6560 |

## 25. Czy segmenter radzi sobie z łatkami w górnej połowie? (`shift_test.py`, `shift_test2.py`, logi: `logi/shift_test.txt`, `logi/shift_test2.txt`)
Wejście sieci i maskę łatki przesuwam w górę (obrazki ADV z walidacji). Odsłonięty pas wypełniam:
(a) zerami, jak w treningu z przesunięciami, co faworyzuje fuseK; (b) fragmentem innego obrazka, co zostało odrzucone, bo przenosi cudzą łatkę (IoU fuseJ do góry 0,345); (c) fragmentem obrazka CZYSTEGO, co jest uczciwe dla obu sieci.
| położenie łatki | fuseJ (a) | fuseK (a) | **fuseJ (c)** | **fuseK (c)** |
|---|---|---|---|---|
| oryginalne (dolna połowa) | 0,613 | 0,599 | 0,613 | 0,599 |
| przy górnej krawędzi | 0,655 | 0,669 | 0,569 | 0,564 |
| przecina środek | 0,576 | 0,633 | 0,556 | 0,575 |

Wniosek: przy uczciwym wypełnieniu przewaga przesunięć zostaje tylko dla łatek przecinających środek (+0,019), a w pozostałych położeniach fuseJ jest lepszy lub równy. Do rozwiązania wybrano fuseJ, bez przesunięć.

## 26. `rozwiazanie.py` v3: zmiany z audytu
- Ramka: soft IoU (identyczne ramki z `audyt_rozwiazania.py` na 1000 obrazków). `inside` liczone wprost jako średnie P w ramce.
- IG na marginesie, mapy zgodne z `cache/igm_*` (różnica 0,0, log: `logi/check_maps_v2.txt`). Cache: `cache/mapy_v2_*.pt`.
- Strata BCE + 0,5·Dice.
- Wynik walidacji raportowany held-out (LR i próg na 4/5, ocena na 1/5).
- Podgląd 12 decyzji testowych w `podglad/`: obrazek z ramką | mapa occlusion | maska sieci; w nazwie pliku margines i p.
- Ostrożniejszy opis: naprawa wabika „zwykle wpływa dużo słabiej” (mediana 0,01 wobec 2,1).

## 27. Uruchomienie `rozwiazanie.py` v3 (log: `logi/rozwiazanie_run3.txt`, `logi/compare_v2_v3.txt`)
Pierwsza próba utknęła na ok. 1,5 h (komputer uśpiony mimo `caffeinate -i`), więc ją przerwałem i uruchomiłem ponownie z `caffeinate -dims` i logiem bez buforowania.
- Walidacja (sieć z 4000 obrazków): IoU ramki na obrazkach z łatką **0,617**, wynik **held-out 0,6671** (v1/v2 tym samym protokołem: 0,6357). Do testu: ramka, gdy p > 0,69.
- Zgłoszenie v3 (sieć z 5000 obrazków): 3790 ramek, 1210 zer. Zapisane jako `zgloszenie_v3_audyt.csv` i w `zgloszenie.csv`; sieć w `cache/siec_v3_5000.pt`.
- Względem v2: ta sama decyzja ramka/zera w 97,0% obrazków. Gdzie obie wysyłają ramkę: średnie IoU 0,767, IoU = 0 w 1,5%.
- Położenie ramek w teście: 69,5% ma y_min < 32, 495 przecina oba środki obrazu (v2: 383).
- Podgląd 12 decyzji w `podglad/`. Przykład 000bb2358c5c: mapa occlusion jest rozmyta, a maska sieci wyraźnie wskazuje jeden prostokąt.

## 28. Notatnik końcowy `BUMAS_P1_rozwiazanie.ipynb` (budowa: `skrypty/zbuduj_notatnik.py`, logi: `logi/notatnik_run{1,2,3}.txt`)
Połączenie `pliki_od_moniki/BUMAS_P1.ipynb` (część I, oryginał bez zmian w swoim katalogu) z rozwiązaniem v3 (część II) i rozszerzonym raportem.
- Część I: wszystkie komórki zachowane. Zmiany: komórki Colab zastąpione jedną komórką konfiguracji (Colab albo dane lokalne); usunięty identyczny duplikat komórki z `calculate_features`; dopisana komórka kontrolna RF i korekta. Oryginalny raport w §7.1 podawał dla modelu 8-cechowego liczby modelu 16-cechowego; w notatniku są już wyniki Colab dla 8 cech: 0,5167 / 0,5336.
- Ponowne uruchomienie RF lokalnie (scikit-learn 1.9.1) daje: 8 cech accuracy 0,527 / ROC-AUC 0,532; 16 cech 0,554 / 0,590 (Colab: 0,5609 / 0,5863).
- Nowe w części II, liczone na całym treningu:
  - ROC-AUC samego marginesu: ADV vs reszta 0,959, ADV vs DECOY 0,957.
  - Spadek marginesu po naprawie medianą na tych samych 8746 fragmentach co RF: mediana 2,98 (łatka) wobec 0,03 (wabik), ROC-AUC 0,950. Na fragmentach testowych z części I 0,958, przy RF 0,590.
- Wagi sieci wczytane z `cache/siec_final.pt` i `cache/siec_final_5000.pt` (`UCZ_OD_NOWA = False`). Walidacja odtworzona: IoU 0,617, IoU > 0,5 w 75,5%, held-out **0,6671**, próg p > 0,69.
- Punkty odniesienia: zawsze ramka 0,4933, zawsze zera 0,2010, wyrocznia obecności 0,6943.
- IoU wg ataku: cw 0,659, mifgsm 0,524, pgd_t 0,654, pgd_u 0,627.
- `zgloszenie.csv` z notatnika jest identyczne bajt w bajt z `zgloszenie_v3_audyt.csv` (3790 ramek, 1210 zer).
- Uruchomienie 1 przerwała zła ścieżka do `sample_submission.csv` (leży w `data/p1_student/`, nie w `test/`). Uruchomienie 2 przeszło; uruchomienie 3 objęło już poprawione opisy RF. Całość trwa kilka minut, bo mapy i wagi są w cache.

## 29. Notatnik z wyjaśnieniami `BUMAS_P1_wyjasnienia.ipynb` (budowa: `skrypty/zbuduj_wyjasnienia.py`, logi: `logi/wyjasnienia_run{1,2}.txt`)
Wersja „do nauki” notatnika końcowego: ten sam kod i te same wyniki, plus objaśnienia (pojęcie / rozumowanie / kod).
- Nowe sekcje: A (klasyfikator, margines, ataki PGD/MI-FGSM/C&W, wabiki, naprawa medianą), B (IoU, próg opłacalności p > 1/(1+IoU)), C (mapa rozwiązania), D (podsumowanie, pytania kontrolne, możliwe ulepszenia, słowniczek, literatura).
- Część I: komórki Moniki bez zmian, z objaśnieniami przed kluczowymi komórkami i „mostem” do części II. Raport końcowy pominięty (jest w notatniku głównym).
- Część II: komórki kodu z komentarzami do prawie każdej linijki (logika bez zmian), rozszerzone objaśnienia map, sieci, soft IoU i decyzji.
- Demonstracje: IoU dla przesuniętych ramek; naprawa na obrazku 498461a86049 (MI-FGSM, ε = 20/255): margines 0,04 → −2,01 po naprawie łatki, 0,35 po naprawie wabika, −2,50 po naprawie całości; obraz całkowy 4×4; soft IoU na sztucznej mapie (znajduje [20 10 44 30]); granica decyzji regresji na walidacji.
- Notatnik nie nadpisuje `zgloszenie.csv`; zapisuje `zgloszenie_z_notatnika_wyjasnien.csv`, identyczne z `zgloszenie.csv` i `zgloszenie_v3_audyt.csv`. Wyniki jak w §28 (held-out 0,6671).
- Uruchomienie 1: bez błędów. Uruchomienie 2: poprawiony zakres osi wykresu granicy decyzji i opisy przykładu naprawy (łatka widoczna przy dużym ε).

## 30. Wynik na tablicy i diagnoza różnicy (skrypt: `skrypty/diag_test_trudny.py`, log: `logi/diag_test_trudny.txt`)
Zgłoszenie #67 (`zgloszenie.csv`, v3, 2026-11-03 07:18): **0,6122** na publicznej połowie testu (2500 obrazków), wobec 0,6671 held-out na walidacji. Błąd standardowy średniej na 2500 obrazkach to ok. 0,008, więc spadek o 0,055 jest realny. Treść zadania: „Część obrazków testowych jest trudniejsza niż treningowe”; w treningu kolumna `tier` = `standard` dla wszystkich, ε 2–20/255, JPEG 90–95.
- Jakość JPEG metodą „JPEG ghost” (ponowna kompresja, minimum błędu; na treningu korelacja z prawdziwą jakością 0,77, średni błąd 1,1): trening 0% obrazków z oszacowaniem 80–89, **test 20,5%** (próbka 1500 obrazków). Test zawiera więc obrazki mocniej skompresowane niż cały trening.
- Margines: rozkład testu zgodny z mieszaniną ok. 75–80% łatek (treść zadania: 80%). Odsetek łatek się nie zmienił.
- Siła szumu (|residuum|) bez zmian: 6,64/255 w obu zbiorach.
- Decyzje: wysłane ramki walidacja 79,0%, test 75,8%. Średnie P w ramce walidacja 0,758, test 0,731; na obrazkach testowych z jakością < 90 średnie P 0,714 i wysłane 73,9%.
- Położenie: 68,8% ramek testowych w górnej połowie; pewność sieci podobna w obu połowach (0,729 vs 0,735).
- Wniosek: walidacja nie zawiera „trudnej” części testu (łatki w górnej połowie, JPEG < 90, możliwe też inne ε), więc jej wynik był zawyżony. Kierunek poprawy: własny generator ataków odtwarzający opis danych (4 ataki z maską, gradient przez JPEG, najmniejsze ε, JPEG 80–95, łatki w całym obrazku), z niego trudna walidacja i dodatkowe dane do uczenia sieci.

## 31. Własny generator ataków (skrypty: `skrypty/generator.py`, `skrypty/syn_zbior.py`, `skrypty/syn_ocena.py`; logi: `logi/syn_*.txt`)
Cel: walidacja i dane uczące podobne do trudnej części testu. Tablica 2026-11-03: Decent Gradient 0,6536, CombAIns 0,6501, my 0,6122.
- Generator wg „Jak powstały dane”: różniczkowalny JPEG (YCbCr, chroma 4:2:0, tablice IJG, kwantyzacja z gradientem „na wprost”; średnia różnica od PIL 0,7–1,4/255), 4 ataki z maską (PGD L∞ 100 kroków bez celu i z celem, MI-FGSM 20 kroków, C&W L2 100 kroków z |δ| ≤ 20/255), najmniejsze działające ε z siatki {2,3,4,6,8,10,12,16,20}/255 (C&W: najmniejsze c) — wyszukiwanie binarne, sukces sprawdzany po prawdziwym JPEG (PIL); wabiki uniform/rademacher/gaussian, odrzucane jeśli zmieniają odpowiedź. Bazy: obrazki treningowe bez łatki (walidacyjne → zbiory walidacyjne, uczące → uczące).
- Szybkość: ResNet-18 przy 64×64 jest ciężki: krok fwd+bwd fp32 0,94 s / 256 obrazków, fp16 0,40 s (używamy fp16 ze skalowaniem straty); paczka 1024 wpada w swap. Komputer ma 16 GB i 13 GB swapu zajętego przez inne programy — pierwsze uruchomienie trudnych zbiorów utknęło (13% CPU), restart z paczką 128 i `empty_cache`.
- Atak z celem w prawdziwych danych: model podaje klasę docelową w 99,8% obrazków pgd_linf_t, a na obrazkach z naprawioną łatką klasa docelowa ma medianę pozycji 1 (85% na pozycji 1) → cel = druga najbardziej prawdopodobna klasa. Pierwsza wersja (losowy cel z 200 klas) miała tylko 38% sukcesu i medianę ε 16/255 (prawdziwe: 8) — poprawione.
- Test wierności (`syn_std_val`, ustawienia treningowe: łatki w dolnej połowie, JPEG 90–95, 201 baz walidacyjnych × 4; 444 obrazki, 283 ADV): mediana ε PGD-u 10/255 (prawdziwe 9), MI-FGSM 8 (10), C&W l2 0,57 (0,72); margines łatek 10/50/90%: 0,04/0,34/1,76 (prawdziwe 0,08/0,46/1,57). Obecne rozwiązanie: IoU 0,564 (prawdziwa walidacja 0,617); cw 0,497, mifgsm 0,429, pgd_u 0,596. Syntetyczne łatki są trochę trudniejsze, ale zachowują się podobnie → nadają się do porównań i douczania.
- Trudne zbiory (łatki w dowolnym miejscu, JPEG 80–95, cel PGD = druga klasa): `syn_hard_val` z baz walidacyjnych — 980 obrazków (751 ADV, 94 DECOY, 135 CLEAN), 905 s; `syn_hard_tr` z baz uczących — 2538 obrazków (1944 ADV, 306 DECOY, 288 CLEAN), 4559 s. Sukces ataków (hard_tr): pgd_u 87,8%, pgd_t 88,6%, mifgsm 58,0%, cw 69,1%; mediana ε 8/255 dla wszystkich L∞, C&W l2 0,50.
- Obecna sieć (`siec_final`) na `syn_hard_val` (log `logi/syn_trening_siec_final.txt`): IoU 0,489 (JPEG<90 0,476, ≥90 0,507; góra 0,481, dół 0,524; cw 0,442, mifgsm 0,368, pgd_t 0,558, pgd_u 0,541); wynik „jak test” (80/20 łatka/brak, grupy JPEG 0,2/0,8) 0,571–0,573. Jest to blisko naszego wyniku na tablicy (0,612) — trudny zbiór dobrze udaje słabszą część testu.

## 32. „Naprawy” w mapie occlusion (skrypty: `skrypty/naprawy.py`, `skrypty/naprawy_lib.py`, `skrypty/mapy_naprawy.py`; logi: `logi/naprawy.txt`, `logi/mapy_naprawy.txt`)
Pytanie: czy łatkę lepiej wskazuje zastępowanie okna czymś innym niż mediana 3×3 (pomysł z nazwy pliku lidera „average repair”)? Miary na obrazkach z łatką: AUC pikseli mapy (łatka vs reszta) i czy maksimum mapy leży w łatce.

| naprawa | prawdziwa wal. AUC | trafienie | trudna syn. AUC | trafienie |
|---|---|---|---|---|
| median3 (obecna) | 0,886 | 62,5% | 0,852 | 56,6% |
| median5 | 0,894 | 65,0% | 0,864 | 62,8% |
| gauss σ=1 | 0,894 | 62,8% | 0,866 | 62,8% |
| JPEG 60 | 0,892 | 61,1% | 0,859 | 60,3% |
| JPEG 40 | 0,900 | 65,0% | 0,873 | 62,2% |
| śr. median3+JPEG60 | 0,908 | 69,6% | 0,882 | 64,7% |
| śr. 4 napraw | 0,910 | 69,6% | 0,884 | 66,7% |

Każda mocniejsza naprawa jest lepsza od median3, a średnia kilku — najlepsza. Do sieci dokładamy 2 kanały: occlusion z median5 i z JPEG 40 (każdy dzielony przez swoje maksimum |·|). Mapy policzone dla train (490 + 495 s), test (467 + 526 s), syn_hard_val (109 + 89 s); cache `occl_<naprawa>_<zbiór>.pt`.

## 33. Warianty sieci: dodatkowe mapy i dane syntetyczne (skrypt: `skrypty/syn_trening.py`; logi: `logi/syn_trening_siec_*.txt`)
Wszystkie uczone 30 epok na tej samej części uczącej (4000 prawdziwych) ± `syn_hard_tr`; oceniane na prawdziwej walidacji (1000) i `syn_hard_val` (980). „Jak test” = 80/20 łatka/brak w grupie jakości, grupy JPEG <90 / ≥90 z wagami 0,2 / 0,8.

| wariant | wejście | dane | prawdziwa IoU | held-out | trudna IoU (<90 / ≥90) | „jak test” trudna |
|---|---|---|---|---|---|---|
| `siec_final` (obecne, tablica 0,6122) | 5 kanałów | 4000 | 0,617 | 0,6671 | 0,489 (0,476 / 0,507) | 0,571 |
| `siec_M_napr` | + occl median5, jpeg40 | 4000 | 0,653 | 0,7054 | 0,541 (0,527 / 0,564) | 0,621 |
| `siec_L_syn` | 5 kanałów | 4000 + 2538 syn. | 0,621 | 0,6754 | 0,504 (0,486 / 0,531) | 0,581–0,588 |
| `siec_N_syn_napr` | + occl median5, jpeg40 | 4000 + 2538 syn. | 0,656 | **0,7105** | **0,559** (0,543 / 0,585) | **0,634–0,638** |

IoU wg ataku (trudna): obecna cw 0,442 / mifgsm 0,368 / pgd_t 0,558 / pgd_u 0,541 → N 0,539 / 0,451 / 0,621 / 0,590. Czasy uczenia: 4000 obr. 1023 s, 6538 obr. ok. 28 min.
Wniosek: dodatkowe mapy occlusion dają najwięcej (+0,04 na prawdziwej, +0,05 na trudnej); dane syntetyczne dokładają trochę (+0,005 / +0,015). Decyzja (próg) dobierana na prawdziwej walidacji działa na trudnej prawie tak samo jak dobierana na niej samej → jest stabilna.
- Uśrednianie map dwóch sieci (M + N, `logi/ens_ocena_MN.txt`): held-out prawdziwa 0,7099, trudna „jak test” 0,6309 — nie lepiej niż samo N (0,7070 / 0,6391). Zostajemy przy jednej sieci typu N.
- Gdzie N traci (`logi/blad_N.txt`, `logi/dekodowanie_N.txt`): pudła (IoU<0,1) tylko 5,3% (prawdziwa) / 8,8% (trudna); przy trafieniach średnie IoU 0,713 / 0,644 → główna strata to precyzja granic (średni |błąd| krawędzi 2,0–2,2 px / 2,7–2,9 px), bez systematycznego przesunięcia (pole ramki / prawdziwe 1,04). Kalibracja mapy P^γ przed wyborem ramki nic nie daje (γ=1 najlepsze). MI-FGSM najtrudniejszy (pudła 14,5%).
- IG z innymi bazami (median5, jpeg40, gauss1; `logi/mapy_naprawy_ig.txt`) na trudnej walidacji: AUC pikseli 0,55–0,57 (|·| 0,61–0,62), tak samo słabo jak obecne IG (0,545) — occlusion ma 0,873. Nie dodajemy.
- Próba ostrzejszych granic: wariant `siec_O_res` = N + residua x − JPEG40(x) i x − median5(x) (po 3 kanały ·10, pełna rozdzielczość, liczone na bieżąco; razem 13 kanałów).

## 34. Kandydat `zgloszenie_v4_N.csv` (skrypt: `skrypty/syn_final.py`, log: `logi/syn_final_v4_N.txt`)
- Sieć: 7 kanałów (5 dotychczasowych + occlusion z median5 i JPEG 40), uczona 30 epok na wszystkich 5000 prawdziwych + `syn_hard_tr` + `syn_hard_val` + `syn_std_val` = 8962 obrazków (1687 s), wagi `cache/v4_N_0.pt`.
- Decyzja dobrana na sieci `siec_N_syn_napr` (4000) na prawdziwej walidacji + trudnej syntetycznej razem, z wagami „jak test”: held-out prawdziwa 0,7070, trudna „jak test” 0,6391; wagi regresji (log margines, logit P, wyraz wolny) = (−3,552, 2,210, 0,159), próg p > 0,64.
- Test: 3898 ramek (78,0%), 1102 zer (poprzednio 3790 ramek); ta sama decyzja co w `zgloszenie.csv` w 94,4%; IoU nowej i starej ramki średnio 0,702 (czyli ramki wyraźnie się przesunęły); ramki w górnej połowie 71,0%.
- Oczekiwanie: obecne rozwiązanie miało 0,667 (walidacja) / 0,571 (trudna) → 0,612 na tablicy; N ma 0,707 / 0,639, więc na tablicy spodziewamy się ok. 0,65–0,68. Plik NIE został wysłany — decyzja należy do zespołu.
- **Wynik na tablicy (zgłoszenie #68, 2026-11-03 11:58): 0,6735** (poprzednio 0,6122; lider Decent Gradient 0,6536). 1102 zer. Ciekawostka: wynik „razem jak test” z doboru decyzji (prawdziwa + trudna walidacja, held-out) wynosił 0,6732 — praktycznie trafił w tablicę, więc ta miara jest dobrym przybliżeniem testu i będziemy jej używać do wyboru kolejnych wariantów.

## 35. Wariant O: residua w pełnej rozdzielczości (log: `logi/syn_trening_siec_O_res.txt`)
`siec_O_res` = N + residua x − JPEG40(x) i x − median5(x) (13 kanałów), 4000 prawdziwych + `syn_hard_tr`.
- Prawdziwa walidacja: IoU 0,675 (N 0,656), held-out 0,7222 (N 0,7105).
- Trudna syntetyczna: IoU 0,577 (N 0,559; JPEG<90 0,556, ≥90 0,608; góra 0,573, dół 0,593); cw 0,552, mifgsm 0,487, pgd_t 0,632, pgd_u 0,603; „jak test” 0,6484–0,6495 (N 0,6335–0,6375).
- Wniosek: dodatkowe residua poprawiają precyzję granic (+0,02 IoU na obu zbiorach). Buduję kandydata `v4_O`; następny wariant P = 4 naprawy w occlusion (median5, jpeg40, gauss1, jpeg60) + 4 residua (21 kanałów).

## 36. Kandydat `zgloszenie_v4_O.csv` (log: `logi/syn_final_v4_O.txt`)
- Sieć 13 kanałów (jak `siec_O_res`), uczona na 8962 obrazkach (5000 prawdziwych + hard_tr + hard_val + std_val), 2421 s (równolegle z innymi obliczeniami); wagi `cache/v4_O_0.pt`.
- Decyzja dobrana na `siec_O_res`: held-out prawdziwa 0,7209, trudna „jak test” 0,6515, **razem „jak test” 0,6865** (v4_N: 0,6732 → tablica 0,6735); wagi (−3,547, 1,923, 0,594), próg p > 0,59.
- Test: 3957 ramek (79,1%), 1043 zer. Względem v4_N: ta sama decyzja w 97,9%, IoU ramek 0,848 (ramki przesunięte o ułamek piksela–piksel). Spodziewany wynik na tablicy ok. 0,686. Nie wysłane — decyzja zespołu.

## 37. Wariant P (4 naprawy) i uśrednianie O + P (logi: `logi/syn_trening_siec_P_4napr.txt`, `logi/ens_ocena_OP.txt`)
- `siec_P_4napr` = occlusion z median5, jpeg40, gauss1, jpeg60 + residua z tych 4 napraw (21 kanałów), 4000 + hard_tr: prawdziwa IoU 0,674, held-out 0,7246; trudna IoU 0,576 (JPEG<90 0,549, ≥90 0,616), „jak test” 0,6558–0,6573. Praktycznie jak O — więcej kanałów już nie pomaga.
- Mapy gauss1/jpeg60 (`logi/mapy_naprawy.txt`): train 530 + 541 s, test 620 + 455 s, hard_val 55 + 103 s, hard_tr 295 s + ok. 300 s.
- Średnia map O i P (różne wejście, podobna jakość): IoU prawdziwa 0,683, trudna 0,580; held-out prawdziwa 0,7336 (O 0,7209, P 0,7245), trudna „jak test” 0,6593 (0,6515 / 0,6574). Inaczej niż M + N (§33) — tu obie sieci są równie dobre, więc uśrednianie pomaga.
- Buduję kandydata `v4_OP` (`skrypty/syn_final_ens.py`): średnia sieci końcowych v4_O i v4_P (8962 obrazki każda), decyzja dobrana na średniej `siec_O_res` + `siec_P_4napr`.
- **Tablica: v4_O = 0,6795** (zgłoszenie #69; v4_N 0,6735). Zysk +0,006 przy +0,013 lokalnie — miara lokalna tym razem trochę przeszacowała (0,6865), ale kierunek się zgadza; różnice rzędu 0,01 są blisko szumu połowy testu (2500 obrazków).

## 38. Kandydat `zgloszenie_v4_OP.csv` (skrypt: `skrypty/syn_final_ens.py`, log: `logi/syn_final_v4_OP.txt`)
- Średnia map dwóch sieci końcowych: v4_O (13 kanałów) i v4_P (21 kanałów, uczona 1553 s na 8962 obrazkach, `cache/v4_P_0.pt`).
- Decyzja na średniej `siec_O_res` + `siec_P_4napr`: held-out prawdziwa 0,7336, trudna „jak test” 0,6593, **razem „jak test” 0,6964** (v4_O 0,6865 → tablica 0,6795); wagi (−3,540, 2,044, 0,604), próg p > 0,61.
- Test: 3938 ramek (78,8%), 1062 zer; vs v4_O: ta sama decyzja 98,9%, IoU ramek 0,908; vs v4_N: 97,6%, 0,844. Spodziewany wynik ok. 0,684–0,69. Nie wysłane — decyzja zespołu.
- **Tablica: v4_OP = 0,6863** (zgłoszenie #70, 13:36). Historia: v3 0,6122 → v4_N 0,6735 → v4_O 0,6795 → v4_OP 0,6863. Lokalne „razem jak test”: 0,6732 / 0,6865 / 0,6964 — tablica ≈ lokalna − 0,00…0,01, kolejność wariantów zgodna.

## 39. Notatniki v4: jedno źródło kodu (budowa: `skrypty/zbuduj_notatniki.py`, logi: `logi/rozwiazanie_v4_run1.txt`, `logi/notatnik_v4_run{2,3}.txt`, `logi/wyjasnienia_v4_run{2,3,4}.txt`)
- `rozwiazanie.py` przepisany na v4_OP i podzielony na sekcje `# %%` (model, dane, naprawy, mapy, generator ×3, wejście sieci, sieć, ramka, decyzja, warianty, zgłoszenie). `python rozwiazanie.py` odtwarza `zgloszenie_v4_OP.csv` bajt w bajt. Stara wersja: `skrypty/rozwiazanie_v3.py`.
- Jeden builder składa oba notatniki z tych sekcji (komórki z definicjami = tekst sekcji, bez kopii kodu):
  - `BUMAS_P1_rozwiazanie.ipynb` (89 komórek): Część I Moniki jak w §28 → Część II w 9 krokach (model i dane, margines, naprawa fragmentu i mapy, generator, dwie sieci, ramka, decyzja, zgłoszenie, historia wersji) → raport (sekcje 12–15 zaktualizowane do v4). Zapisuje `zgloszenie.csv`.
  - `BUMAS_P1_wyjasnienia.ipynb` (55 komórek): pojęcia A (margines, ataki, wabiki, naprawy, JPEG), B (IoU, asymetria punktów), C (schemat), kroki 1–12 z „Co robimy i dlaczego / Na co patrzeć”, D (podsumowanie, pytania kontrolne, słowniczek, literatura). Demonstracje: IoU przesuniętych ramek; naprawa łatki i wabika na obrazku 238 (6fc73c42337c, C&W: margines 1,77 → −6,24 po naprawie łatki medianą 3×3, 1,90 po naprawie wabika); różniczkowalny JPEG vs PIL (1,41 / 1,10 / 0,74 na 255 przy q 80 / 90 / 95); atak PGD na żywo w górnej połowie (JPEG 85, ε = 16/255, margines 6,34 → 0,24); 13 kanałów sieci O; obraz całkowy; soft IoU; granica decyzji. Zapisuje `wyniki_posrednie/zgloszenie_z_notatnika_wyjasnien.csv`.
- Stare notatniki v3 i ich buildery: `wyniki_posrednie/BUMAS_P1_*_v3.ipynb`, `skrypty/zbuduj_*_v3.py`; poprzednie `zgloszenie.csv` (v3) = `zgloszenie_v3_przed_v4.csv`.
- Wyniki w notatnikach (z cache): ROC-AUC marginesu 0,959; spadek marginesu po naprawie na 8746 fragmentach 0,950 (na fragmentach testowych z części I 0,958 wobec RF 0,590); AUC pikseli occlusion 0,886–0,900, średnia 5 map 0,915; IoU O / P / O+P: prawdziwa 0,675 / 0,674 / 0,683, trudna 0,577 / 0,576 / 0,580; held-out prawdziwa 0,7336, trudna „jak test” 0,6593, razem 0,6964; odniesienia: zawsze ramka 0,5141, zawsze zera 0,2000, wyrocznia obecności 0,7141; wagi (−3,54, 2,044, 0,604), próg 0,61. Test: 3938 ramek, 1062 zer, 71,6% wysłanych ramek w górnej połowie.
- **Oba CSV identyczne bajt w bajt z `zgloszenie_v4_OP.csv`** (tablica 0,6863). Wykonanie: ok. 5 min na notatnik.
- Uwaga techniczna: `jupyter nbconvert` bez `.venv/bin` w PATH uruchamia kernel z Pythonem Homebrew (brak torch/sklearn; `logi/*_v4_run1_zly_kernel.txt`). Uruchamiać: `PATH=$PWD/.venv/bin:$PATH .venv/bin/python -I -m jupyter nbconvert --to notebook --execute --inplace NOTATNIK.ipynb`.

## 40. Interaktywna strona z wyjaśnieniem (dane: `skrypty/strona_dane.py`, log: `logi/strona_dane.txt`, budowa: `skrypty/zbuduj_strone.py`)
- Strona: `ukryta-latka-krok-po-kroku.html` (2,36 MB, bez zewnętrznych danych). Opublikowana jako prywatny artefakt: https://claude.ai/artifact/9wkLp3tUKPVD9k6aVMKcWX. Starszy przewodnik `przewodnik-p1.html` (https://claude.ai/artifact/KJqSBBSBwVBuV8coRQTJtn) bez zmian.
- Pliki robocze w `wyniki_posrednie/strona/`: `szablon.html` (treść i kod strony), `dane.json` (prawdziwe dane z cache), `podglad.html` (ta sama strona w lokalnym szkielecie). Przebudowa: `.venv/bin/python -I wyniki_posrednie/skrypty/zbuduj_strone.py`. Fragmenty kodu na stronie to dosłowny tekst funkcji z `rozwiazanie.py`.
- Dane na stronie: marginesy 5000 obrazków, spadki dla 8746 fragmentów, 1980 wierszy decyzji, 11 okazów (mapy, residua, kanały sieci, ramka, decyzja), 5 rund gry, siatka ataku na obrazku 577 (ε, JPEG 95/85), rozkłady położeń ramek.
- Interakcje: gra „łatka czy wabik”, przeciąganie ramek (IoU), wartość oczekiwana ramki, suwak ataku, histogram marginesów, naprawa okna i przejazd 49 okien, kanały sieci O/P, pole widzenia warstw, wyszukiwanie ramki w przeglądarce, suwak progu decyzji.
- Sprawdzone w przeglądarce: JS `bestBox` daje tę samą ramkę co Python na 11 okazach; brak błędów w konsoli; brak poziomego przewijania przy 1120 px i 375 px; motyw jasny i ciemny; działa gra, zmiana okazu, przejazd okien, suwaki decyzji i warstw, przeciąganie ramek (zdarzenia wskaźnika wywołane skryptem). Podgląd po publikacji na claude.ai nie był oglądany.


## 41. Usprawnienia v5: poprawność, pamięć i odtwarzanie (2026-11-05)

- `rozwiazanie.py` ma domyślny tryb predykcji (`--predict`): wczytuje gotowe modele i zapisaną regresję oraz próg z `cache/decyzja.json`. Nie ładuje treningu ani generatora. Kalibracja zawiera kolejność kanałów i SHA-256 wag; zmiana wag bez kalibracji przerywa predykcję.
- `--validate` uruchamia ocenę odniesienia O+P i zapisuje osobny `cache/decyzja_v4_OP.json`. `--retrain` jawnie uczy modele odniesienia ponownie. Nowe eksperymenty zapisują osobne wagi, nie nadpisując modeli v4.
- Walidacja regresji i progu grupuje po `base_id`: oryginał i jego warianty syntetyczne pozostają razem. Pięć podziałów w eksperymencie używa tych samych 1980 obrazów, więc rozrzut między nimi nie jest przedziałem ufności ani niezależnym testem generalizacji.
- Poprawiono ustawianie ziarna PRZED inicjalizacją sieci i liczbę kroków OneCycle (`epochs * ceil(N/32)`). Zamrożono parametry szybkiego ResNetu, zachowując gradient względem obrazu. IG obsługuje także ostatnią paczkę krótszą niż 50 obrazów.
- Residuum mediany 3×3, dane treningowe na GPU i TTA są liczone partiami. Wejścia treningowe powstają dopiero, gdy trzeba uczyć; walidacja oblicza residua tylko dla odłożonych obrazów. Przy zmianie konfiguracji zwalniane jest poprzednie wejście, a przy dwóch sieciach O to samo wejście jest używane ponownie.
- `best_box`: dla ustalonego rozmiaru soft IoU rośnie z sumą P w ramce. Najpierw bierzemy maksimum sumy, potem jedno dzielenie na obraz/rozmiar. Test na 1000 mapach porównuje ramki i pewność z wcześniejszym kodem bez tolerancji.
- `skrypty/sprawdz_usprawnienia_v5.py`: 8 testów zakończonych powodzeniem (`logi/testy_usprawnien_v5.txt`), obejmujących zgodność numeryczną, granice paczek, grupowanie baz, ziarno i powiązanie decyzji z wagami.
- Pełna predykcja O+P (`logi/predykcja_v4_sprawdzenie.txt`): 211,95 s, 3938 ramek, 1062 zer. `zgloszenie_v4_sprawdzenie.csv` IDENTYCZNE bajt w bajt z archiwalnym `zgloszenie_v4_OP.csv`. Czas obejmuje wczytanie i obliczenia z istniejącymi mapami; nie jest pomiarem przyspieszenia względem identycznego uruchomienia starego kodu.
- `--balance-synthetic`: zachowano wszystkie 2538 pierwotnych obrazów i metadane, dopisano 364 udane ataki (PGD bez celu 15, MI-FGSM 204, C&W 145). Zbiór `syn_hard_tr_balanced.pt` ma 2902 obrazy: 4 × 577 ADV i 594 bez ataku. Bazy wyłącznie z części treningowej, sprawdzono rozłączność z walidacją. Zapis po każdej paczce pozwala wznowić generator.
- Kopie poprzedniego źródła, buildera i wykonanych notatników: `skrypty/rozwiazanie_v4_przed_usprawnieniami.py`, `skrypty/zbuduj_notatniki_v4.py`, `BUMAS_P1_*_v4.ipynb` w `wyniki_posrednie/`.
- Porównanie O+P / O+O / O+O z drugą siecią uczoną na uzupełnionym zbiorze: `skrypty/usprawnienia_v5.py`. Wyniki kolejnych etapów są zapisywane w `logi/usprawnienia_v5.json`; szczegóły końcowego wyboru poniżej po ukończeniu treningów.


## 42. Wyniki porównania v5 (2026-11-05/06)

Obie nowe sieci uczono po 30 epok, z ziarnem 1 ustawionym przed inicjalizacją: `v5_O_seed1` na 6538 obrazach i `v5_O_balanced_seed1` na 6902. Zachowano istniejącą architekturę (13 kanałów, szerokość 48). Oceniono 1000 rzeczywistych + 980 trudnych syntetycznych obrazów, powtarzając pięcioczęściową walidację grupową dla ziaren 0–4. Wszystkie liczby poniżej dotyczą tych samych danych i podziałów.

| Wariant | Średnia 5 podziałów | IoU rzeczywista | IoU trudna | IoU MI-FGSM (trudna) |
|---|---:|---:|---:|---:|
| baseline_OP | 0.694952 | 0.682738 | 0.579871 | 0.489359 |
| OO | 0.686265 | 0.673553 | 0.573209 | 0.488620 |
| OO_balanced | 0.686944 | 0.674008 | 0.574328 | 0.495659 |
| OP_balanced | 0.693944 | 0.682205 | 0.579550 | 0.496431 |

- `OO`: stara O + nowa O z niezmienionym syntetycznym treningiem. `OO_balanced`: stara O + nowa O z uzupełnionym treningiem. `OP_balanced`: ta sama nowa O + dotychczasowa P. Każde zgłoszenie nadal wymaga dwóch sieci.
- **Wybrano dotychczasowe O+P.** Dodatkowe przykłady poprawiły MI-FGSM, ale nie podniosły wyniku łącznego. `OP_balanced` był niżej od O+P w każdym z pięciu podziałów; średnia różnica wyniosła −0,001008. Wyników nie interpretujemy jako niezależnego testu ani gwarancji wyniku tablicy.
- Nie wykonano zbędnego treningu końcowego nowych wariantów: żaden nie pobił odniesienia. (Stan w chwili tego wpisu; trening końcowy wykonano później, zob. §43.) Wagi zgłoszenia pozostają `v4_O_0.pt` i `v4_P_0.pt`. Współczynniki decyzji (−3,5398505763; 2,0442356892; 0,6041003926) i próg 0,61 są identyczne z v4_OP.
- Szczegóły: `logi/usprawnienia_v5.json` (pełne wartości i pięć wyników każdego wariantu), `logi/usprawnienia_v5.txt` (treningi), `logi/usprawnienia_v5_pelne.txt` (końcowe porównanie i zapis CSV). Po obu treningach zatrzymano tylko powtarzaną predykcję pośrednią, aby wykonać rozszerzone porównanie z P; zapisane modele i ich walidację wykorzystano ponownie.
- Kod eksperymentu odtwarza porównanie z zapisanych wag i map. `cache/decyzja.json` i `cache/decyzja_v5.json` wskazują wybrany wariant; użyteczny wynik tej iteracji to poprawność walidacji, mniejsze obciążenie pamięci i osobna szybka predykcja, bez pogorszenia zgłoszenia.


## 43. Trzy zgłoszenia v5 po pełnym treningu (`zgloszenia_v5/`, skrypt: `skrypty/przygotuj_zgloszenia_v5.py`, log: `logi/zgloszenia_v5_full.txt`, 2026-11-06)

Po §42 przygotowano pliki dla wszystkich trzech wariantów, niezależnie od lokalnego rankingu. Skrypt nie nadpisuje `zgloszenie.csv` ani `cache/decyzja.json`. Sieci końcowe `v5_O_final_seed1` i `v5_O_balanced_final_seed1` uczono po 30 epok.

| Plik | Sieci | Średnia 5 podziałów | Próg | Ramki / zera | Ta sama decyzja co v4_OP | IoU ramek z v4_OP |
|---|---|---:|---:|---:|---:|---:|
| `zgloszenie_v5_OP_balanced_full.csv` | nowa O (uzupełniony trening) + P | 0.693944 | 0,60 | 3942 / 1058 | 99,1% | 0,934 |
| `zgloszenie_v5_OO_balanced_full.csv` | stara O + nowa O (uzupełniony trening) | 0.686944 | 0,59 | 3951 / 1049 | 98,8% | 0,907 |
| `zgloszenie_v5_OO_full.csv` | stara O + nowa O (ziarno 1) | 0.686265 | 0,59 | 3956 / 1044 | 98,9% | 0,908 |

- Sprawdzone: po 5000 poprawnych wierszy, id zgodne z `sample_submission.csv`, SHA-256 zgodne z `zgloszenia_v5/manifest.json`. Opisy i polecenia odtworzenia: `zgloszenia_v5/OPISY_ZGLOSZEN.txt`.
- Żaden nie ma lokalnie wyniku wyższego niż O+P (0.694952), więc wybrane zgłoszenie pozostaje v4_OP. Wyniki tych plików na tablicy nie są znane w tym dzienniku.


## 44. Aktualizacja strony i notatników do v5 (2026-11-06; logi: `logi/strona_dane_v5.txt`, `logi/rozwiazanie_v5_aktualizacja.txt`, `logi/wyjasnienia_v5_aktualizacja.txt`)

- Strona: `strona_dane.py` przeliczony z obecnym kodem (asercja 0,6968 zamiast 0,6964). W `dane.json` zmieniły się tylko dwie liczby: `held_out.hard` 0,65934 → 0,66093 i `held_out.both` 0,69638 → 0,69681. Okazy, mapy, gra, siatka ataku i decyzja bez zmian. Poprzednia wersja: `archiwum/strona_v4/`.
- Tekst strony: ocena grupowa po obrazach bazowych, średnia 5 podziałów 0,6950, wiersz „v4_OP, ocena v5”, tabela wariantów v5, polecenia `--validate` i `--retrain`, pliki `zgloszenia_v5/` i `decyzja.json`, słowniczek. Fragmenty `best_box` i `held_out` składają się z obecnego `rozwiazanie.py`.
- Wykres historii i wiersze v3–v4_OP zostały przy wynikach z czasu wysłania (podział po wierszach), bo starszych wersji nie liczono oceną grupową. Strona i notatniki mówią o tym wprost.
- Sprawdzone w przeglądarce (`podglad.html`): JS `bestBox` daje tę samą ramkę co Python na 11 okazach, brak błędów w konsoli, brak poziomego przewijania przy 375 px. Artefakt opublikowany pod tym samym adresem (wersja 2).
- Notatniki: `zbuduj_notatniki.py` dostał uwagę o `zgloszenia_v5/` i o wynikach grupowych pod tabelą historii. Kopie sprzed zmiany przeniesione do Kosza przy porządkach (§48). Oba wykonane bez błędów; held-out 0,7336 / 0,6609 / 0,6968.
- `zgloszenie.csv` i `zgloszenie_z_notatnika_wyjasnien.csv` po wykonaniu identyczne z `zgloszenie_v4_OP.csv` (SHA-256 05fab905…).
- Bez zmian: `WYNIKI.md` i `ZADANIE.md` (kopie portalu z 27 października, odświeżenie wymaga logowania), `przewodnik-p1.html`.


## 45. Porównanie z `BUMAS_P1_analysis_PL.ipynb` (2026-11-07; skrypt: `skrypty/powtorz_analysis_PL.py`, log: `logi/powtorz_analysis_PL.txt`)

- Notatnik z folderu Pobrane (26 komórek, wyniki z Colab) nie jest kopią Części I, która pochodzi z `pliki_od_moniki/BUMAS_P1.ipynb`. Układem odpowiada skróconej wersji `pliki_od_moniki/BUMAS_P1_analysis_EN.ipynb`, która nie ma zapisanych wyników. Pliku nie skopiowano do projektu.
- Powtórzenie kodu na lokalnych danych daje te same liczby, poza Random Forest: 0,521 lokalnie, 0,531 w notatniku.
- Brak w naszych plikach: testy KS łatka/wabik (x_min 7,89e-14, y_min 0,803, x_max 5,34e-13, y_max 3,26e-08), najlepsza stała ramka 0,2019 (18, 34, 44, 60), AUC pojedynczych cech 0,476–0,515, AUC pewności softmax 0,115, AUC spadku marginesu wg ε (0,852 / 0,963 / 0,987 / 0,993), KS trening/test (0,018 / 0,015 / 0,013), `train_meta.csv`.
- Częściowo: tabela ε wg ataku i rozkład JPEG (w notatnikach mediany siły dla zbiorów i zakres JPEG), odsetek zmian klasy 0,944 / 0,180 (dziennik §4: 0,931 / 0,188 na próbie).
- Różnice bez wpływu na wnioski: spadek marginesu AUC 0,954 wobec naszego 0,950; ta sama definicja, przyczyny nie sprawdzano.


## 46. Nowa Część I: `BUMAS_P1_analysis_PL.ipynb` od Moniki (2026-11-07; logi: `logi/rozwiazanie_analiza_PL.txt`, `logi/wyjasnienia_analiza_PL.txt`)

- Nowa wersja od Moniki zapisana w `pliki_od_moniki/BUMAS_P1_analysis_PL.ipynb`. Zastępuje starą Część I w `BUMAS_P1_rozwiazanie.ipynb` (`pliki_od_moniki/BUMAS_P1.ipynb` zostaje jako archiwum). Kopie sprzed zmiany: `archiwum/notatniki/BUMAS_P1_*_przed_analiza_PL.ipynb`, `skrypty/zbuduj_notatniki_v5_przed_analiza_PL.py`.
- Treść skopiowana komórka po komórce. Zmiany: tytuł „# Część I. Analiza”, ścieżki Colab/lokalnie w pierwszej komórce, `OUT = ROOT / "p1_outputs"` przy eksporcie oraz jedna uwaga redakcyjna o Random Forest (0,531 w Colabie, 0,521 lokalnie).
- `p1_outputs/train_meta.csv` powstaje teraz przy wykonaniu notatnika.
- Część II: dodana komórka ze ścieżkami; porównanie z Random Forest liczone na tych samych obrazkach testowych: spadek marginesu 0,9398 wobec 0,5207 (wszystkie 8746 fragmentów: 0,9504). Wcześniejsze 0,958 wobec 0,590 dotyczyło innego podziału i 16 cech.
- Raport: stare sekcje 1–11 opisywały poprzednią analizę, więc zastąpiła je krótka sekcja wniosków z nowej Części I. Sekcje 12–15 mają teraz numery 2–5. Tekst `BUMAS_P1_wyjasnienia.ipynb` odwołuje się do nowych liczb.
- Dwie poprawki liczb (0,96 → 0,94 i 0,95) wpisano po wykonaniu do buildera i do markdownu obu notatników, bez ponownego wykonania.
- `zgloszenie.csv` i `zgloszenie_z_notatnika_wyjasnien.csv` identyczne z `zgloszenie_v4_OP.csv`. Stronę zaktualizowano później (§47).


## 47. Strona po nowej Części I (2026-11-07)

- `szablon.html`: sekcja „Wygląd fragmentu” opisuje 7 statystyk pikseli, AUC cech 0,476–0,515 i stałą ramkę 0,2019. Porównanie AUC: Random Forest 0,521 wobec spadku marginesu 0,940 (wcześniej 0,532 / 0,590 / 0,958). Dodano AUC według siły ataku (0,852 i 0,993) oraz plik `p1_outputs/train_meta.csv`. `dane.json` bez zmian. Poprzednia wersja: `archiwum/strona_przed_analiza_PL/`.
- Sprawdzone w `podglad.html`: nowe paski, brak błędów w konsoli, brak poziomego przewijania przy 375 px. Artefakt opublikowany pod tym samym adresem (wersja 3).


## 48. Porządki w folderze (2026-11-07; lista operacji: `logi/porzadki_2026-11-07.txt`)

- Do Kosza (`~/.Trash/bumas_p1_porzadki_2026-11-07/`, ścieżki zachowane, 10 MB): pliki `.DS_Store`, `__pycache__`, kopie CSV identyczne bajt w bajt (`zgloszenie_v4_sprawdzenie.csv`, `zgloszenie_z_notatnika_wyjasnien.csv`, `zgloszenie_v3_audyt.csv`, `zgloszenie_przed_notatnikiem.csv`), robocze kopie sprzed §44 (`BUMAS_P1_*_v5_przed_aktualizacja.ipynb`, `skrypty/zbuduj_notatniki_v5_przed_aktualizacja.py`) oraz dwa generowane `podglad.html` z archiwów strony. Notatnik wyjaśnień odtwarza `zgloszenie_z_notatnika_wyjasnien.csv` przy wykonaniu.
- Przeniesione: stare notatniki z `wyniki_posrednie/` do `archiwum/notatniki/`, kopie strony do `archiwum/strona_v4/` i `archiwum/strona_przed_analiza_PL/`. Starsze wpisy dziennika mogą podawać dawne ścieżki notatników.
- Sprawdzone: `rozwiazanie.py --predict` po porządkach daje plik identyczny z `zgloszenie.csv`. Cache bez zmian.


## 49. Stary cache w Koszu (2026-11-07; logi: `logi/porzadki_2026-11-07.txt`, `logi/porzadki_status.txt`, `logi/testy_po_porzadkach.txt`)

- Na prośbę zespołu 52 pliki (1,46 GiB) przeniesiono z `cache/` do `~/.Trash/bumas_p1_porzadki_2026-11-07/wyniki_posrednie/cache/`: m.in. `fuse*`, `maps_*`, `mapy_train/test`, `occlm_*`, `igm_*`, `train.npy`, `test.npy`, starsze sieci `siec_*` i `v4_N_0.pt`. `fuseJ_Pval_tta.pt` został, bo używa go `sprawdz_usprawnienia_v5.py`.
- Sprawdzone po przeniesieniu: oba notatniki bez błędów, 8 testów zaliczonych, w `cache/` nie powstał żaden nowy plik, `zgloszenie.csv` i `zgloszenie_z_notatnika_wyjasnien.csv` identyczne z `zgloszenie_v4_OP.csv`. Nie uruchamiano `--retrain` ani `usprawnienia_v5.py`.
- Starsze skrypty w `skrypty/` (eksperymenty fuse, v3, v4_N) mogą bez tych plików nie działać. Ich liczby zostają w tym dzienniku i w logach.


## 50. Raport bez wyników z tablicy (2026-11-07)

- Z raportu w `BUMAS_P1_rozwiazanie.ipynb` usunięto wiersz „Tablica” i zdanie o przeszacowaniu lokalnej oceny. Dodano lokalny wynik oceny grupowej (0,7336 / 0,6609 / 0,6968, średnia z 5 podziałów 0,6950). Zmiana w builderze i w tekście notatnika, bez ponownego wykonania. Wyniki z tablicy zostają poza raportem: w nagłówku i punkcie 9 notatnika, w notatniku wyjaśnień i na stronie.


## 51. Wyniki z tablicy usunięte z notatników i strony (2026-11-07; logi: `logi/notatniki_bez_tablicy_status.txt`)

- Z `BUMAS_P1_rozwiazanie.ipynb`, `BUMAS_P1_wyjasnienia.ipynb`, strony, artefaktu (wersja 4) i nagłówka `rozwiazanie.py` usunięto wyniki z tablicy i wnioski oparte na nich. Tabele historii mają tylko kolumny lokalne, a wykres na stronie pokazuje held-out na prawdziwej i trudnej walidacji. Wersje sprzed zmiany: `archiwum/notatniki/*_z_tablica.ipynb`, `archiwum/strona_z_tablica/`, `archiwum/rozwiazanie_z_tablica.py`, `skrypty/zbuduj_notatniki_z_tablica.py`.
- Świadomie bez zmian: ten dziennik, `zgloszenia_v5/OPISY_ZGLOSZEN.txt`, `zgloszenia_v5/manifest.json`, archiwum.
- Podczas tej pracy z projektu zniknęły `pliki_od_moniki/` i `WYNIKI.md`, a z folderu Pobrane `BUMAS_P1_analysis_PL.ipynb`. Usunięcie było zamierzone (potwierdzone przez zespół), więc plików nie przywracano. Builder czyta teraz Część I z `skrypty/czesc_I_analiza.json` (27 komórek z poprzedniego notatnika), a nagłówek notatnika podaje samą nazwę pliku. `skrypty/powtorz_analysis_PL.py` wymaga oryginału, więc bez niego nie zadziała.
