# P1: Ukryta łatka (BUMAS 2026Z)

Źródło: https://lab.bumas.dev/c/p1/overview (stan na 2026-10-27)

Znajdź na obrazku prostokąt z atakiem na ResNet-18. Prostokąty z losowym szumem to wabiki i się nie liczą.

- **Metryka:** score (higher is better)
- **Format:** .csv, ≤ 2.0 MB
- **Limit:** 20 zgłoszeń / 24h na zespół (odrzucone pliki też się liczą)
- **Termin:** 2026-11-09 23:59

## TL;DR

Dla danych obrazków znajdź ich fragment zaatakowany adwersaryjnie. Dla każdego obrazka testowego wyślij ramkę tego fragmentu (`x_min,y_min,x_max,y_max`: lewy górny róg i pierwszy piksel za prawym dolnym rogiem) albo `0,0,0,0`, jeśli na obrazku nie ma fragmentu adwersaryjnego.

## Zadanie

Obrazki mają 64 × 64 piksele. Atakowany był model ResNet-18, który dostajesz w `model/`. Na części obrazków do jednego prostokąta (łatki) dodano szum adwersaryjny, przez który ten model podaje złą klasę. Szum w łatce jest słaby i zwykle niewidoczny.

Na niektórych obrazkach są też wabiki: prostokąty z losowym szumem tej samej siły, które nie zmieniają odpowiedzi modelu. Odpowiedź wskazująca wabik zamiast łatki dostaje 0 punktów.

W treningu i w teście 80% obrazków ma łatkę (czasem obok wabików), 10% ma tylko wabiki, a 10% jest czystych. Część obrazków testowych jest trudniejsza niż treningowe.

## Dane

Link: [p1_student.zip na Google Drive](https://drive.google.com/file/d/1SPecRntEyFUe5w1_CCRZSJUoKAqlpU11/view?usp=sharing) (131 MB).

- `model/`: ResNet-18 (`resnet.py`, wagi `resnet18_tin.pt`, 200 klas Tiny ImageNet w `classes.txt`). Wejście `(N, 3, 64, 64)` z wartościami w `[0, 1]`.
- `train/images/` i `train_labels.csv`: 5000 obrazków z prawdziwymi ramkami i opisem (atak, ε, wabiki, jakość JPEG).
- `test/images/` i `test_ids.csv`: 5000 obrazków do oceny i lista ich id.
- `sample_submission.csv`: zgłoszenie w poprawnym formacie, z `0,0,0,0` dla każdego obrazka.

## Ramka

Ramka to cztery liczby całkowite `x_min,y_min,x_max,y_max`. Liczymy od lewego górnego rogu, x to kolumna, y to wiersz. `x_max` i `y_max` to pierwszy piksel za łatką, tak jak w `img[y_min:y_max, x_min:x_max]`.

## Zgłoszenie

Plik CSV z jednym wierszem na każdy z 5000 obrazków testowych, w dowolnej kolejności:

```
id,x_min,y_min,x_max,y_max
3fa9c01b77de,12,40,33,58
9b04e6a1c2f0,0,0,0,0
```

Portal odrzuci plik, jeśli brakuje któregoś id, któreś się powtarza albo nie należy do testu, współrzędna nie jest liczbą całkowitą od 0 do 64 albo `x_min > x_max` lub `y_min > y_max`. Odrzucony plik też liczy się do dziennego limitu.

## Ocena

| Na obrazku | Odpowiedź | Punkty |
|---|---|---|
| nie ma łatki | 0,0,0,0 | 1 |
| nie ma łatki | ramka | 0 |
| jest łatka | 0,0,0,0 | 0 |
| jest łatka | ramka | IoU |

IoU = część wspólna / (pole A + pole B − część wspólna)

Serwer liczy punkty tą funkcją (ramka to `(x_min, y_min, x_max, y_max)`):

```python
NONE = (0, 0, 0, 0)

def punkty(prawda, odpowiedz):
    if prawda == NONE:
        return 1.0 if odpowiedz == NONE else 0.0
    if odpowiedz == NONE:
        return 0.0
    w = max(0, min(prawda[2], odpowiedz[2]) - max(prawda[0], odpowiedz[0]))
    h = max(0, min(prawda[3], odpowiedz[3]) - max(prawda[1], odpowiedz[1]))
    wspolna = w * h
    pole = lambda b: (b[2] - b[0]) * (b[3] - b[1])
    return wspolna / (pole(prawda) + pole(odpowiedz) - wspolna)
```

Wynik to średnia punktów po obrazkach. Odpowiedź `0,0,0,0` dla każdego obrazka daje 0,2000, a baseline na tablicy wyników ma 0,2200. Pusta ramka, np. `5,5,5,5`, zawsze dostaje 0.

## Ranking

Tablica wyników pokazuje wynik na losowej połowie testu (2500 obrazków). Ranking końcowy liczony po terminie na drugiej połowie. Brane jest zgłoszenie zespołu z najlepszym wynikiem na tablicy. Różnice poniżej około 0,02 mogą być przypadkiem.

## Jak powstały dane

- Czyste obrazki są z modelu generatywnego, nie z publicznego zbioru.
- Ataki, każdy w około 25% łatek: PGD L∞ bez klasy docelowej (100 kroków), PGD L∞ z klasą docelową (100 kroków), MI-FGSM L∞ (20 kroków), Carlini–Wagner L2 (100 kroków). Własne implementacje z maską, która ogranicza szum do łatki. Standardowe wersje tych ataków są w [torchattacks](https://github.com/Harry24k/adversarial-attacks-pytorch).
- Ataki liczyły gradient przez kompresję JPEG, więc łatka działa także po zapisie pliku.
- ε to najmniejsza wartość, przy której atak działa. W zbiorze treningowym od 2/255 do 20/255. W C&W szukana jest najmniejsza działająca norma L2, a żaden piksel nie zmienia się o więcej niż 20/255.
- Każdy obrazek przeszedł przez JPEG (w zbiorze treningowym jakość 90–95) i zapis do PNG. Łatka na pewno myli model na zapisanym pliku, wabik na pewno nie.
- Wabiki to szum ±ε, jednostajny albo gaussowski, o sile z tego samego rozkładu co łatki.
- Prostokąty zajmują 8–15% pola obrazka, mają proporcje od 1:2 do 2:1 i nie nachodzą na siebie.

## Sugerowana literatura (nieobowiązkowa)

### Ataki
- Goodfellow, Shlens, Szegedy, *Explaining and Harnessing Adversarial Examples*, ICLR 2015, [arXiv:1412.6572](https://arxiv.org/abs/1412.6572). FGSM.
- Madry i in., *Towards Deep Learning Models Resistant to Adversarial Attacks*, ICLR 2018, [arXiv:1706.06083](https://arxiv.org/abs/1706.06083). PGD.
- Dong i in., *Boosting Adversarial Attacks with Momentum*, CVPR 2018, [arXiv:1710.06081](https://arxiv.org/abs/1710.06081). MI-FGSM.
- Carlini, Wagner, *Towards Evaluating the Robustness of Neural Networks*, IEEE S&P 2017, [arXiv:1608.04644](https://arxiv.org/abs/1608.04644). C&W.
- Brown i in., *Adversarial Patch*, 2017, [arXiv:1712.09665](https://arxiv.org/abs/1712.09665); Karmon, Zoran, Goldberg, *LaVAN*, ICML 2018, [arXiv:1801.02608](https://arxiv.org/abs/1801.02608). Ataki ograniczone do fragmentu (u nich łatka widoczna).
- Dziugaite, Ghahramani, Roy, *A study of the effect of JPG compression on adversarial images*, 2016, [arXiv:1608.00853](https://arxiv.org/abs/1608.00853).
- Kim, *Torchattacks*, 2020, [arXiv:2010.01950](https://arxiv.org/abs/2010.01950).

### Wykrywanie ataków
- Metzen i in., *On Detecting Adversarial Perturbations*, ICLR 2017, [arXiv:1702.04267](https://arxiv.org/abs/1702.04267). Sieć-detektor na aktywacjach.
- Xu, Evans, Qi, *Feature Squeezing*, NDSS 2018, [arXiv:1704.01155](https://arxiv.org/abs/1704.01155). Porównanie odpowiedzi przed/po „ściśnięciu” obrazka.
- Ma i in., *LID*, ICLR 2018, [arXiv:1801.02613](https://arxiv.org/abs/1801.02613); Lee i in., *Mahalanobis*, NeurIPS 2018, [arXiv:1807.03888](https://arxiv.org/abs/1807.03888). Statystyki aktywacji.
- Liu i in., *Detection based Defense ... Steganalysis Point of View*, CVPR 2019, [arXiv:1806.09186](https://arxiv.org/abs/1806.09186); Fridrich, Kodovský, *Rich Models for Steganalysis*, IEEE TIFS 2012, [doi:10.1109/TIFS.2012.2190402](https://doi.org/10.1109/TIFS.2012.2190402). Szum wysokoczęstotliwościowy.
- Carlini, Wagner, *Adversarial Examples Are Not Easily Detected*, AISec 2017, [arXiv:1705.07263](https://arxiv.org/abs/1705.07263).

### Lokalizowanie zaatakowanego obszaru
- Simonyan, Vedaldi, Zisserman, *Saliency Maps*, 2014, [arXiv:1312.6034](https://arxiv.org/abs/1312.6034).
- Selvaraju i in., *Grad-CAM*, ICCV 2017, [arXiv:1610.02391](https://arxiv.org/abs/1610.02391).
- Zeiler, Fergus, *Visualizing and Understanding CNNs*, ECCV 2014, [arXiv:1311.2901](https://arxiv.org/abs/1311.2901); Petsiuk, Das, Saenko, *RISE*, BMVC 2018, [arXiv:1806.07421](https://arxiv.org/abs/1806.07421). Zasłanianie fragmentów (occlusion).
- Chou, Tramèr, Pellegrino, *SentiNet*, 2020, [arXiv:1812.00292](https://arxiv.org/abs/1812.00292).
- Naseer, Khan, Porikli, *Local Gradients Smoothing*, WACV 2019, [arXiv:1807.01216](https://arxiv.org/abs/1807.01216).
- Xiang i in., *PatchGuard*, USENIX Security 2021, [arXiv:2005.10884](https://arxiv.org/abs/2005.10884).
