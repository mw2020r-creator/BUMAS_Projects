# Wyniki metod P3: gdzie co leży

Każda metoda ma notatnik `metoda_N_*.ipynb` i folder `wyniki_metoda_N/`. Pliki z Dysku (`Mój dysk/bumas_p3/wyniki_p3`) są tu skopiowane bez zmian. Oryginały na Dysku zostały, bo notatniki w Colabie czytają je stamtąd.

| Folder | Tablica | Zawartość |
|---|---|---|
| `wyniki_metoda_1/` | 0,659 | `submission_metoda_1.csv`; `oof_metoda_1.csv` (oceny spoza próby na known); `cechy_modeli_p3.csv` (cechy Metody 1, używane też przez Metodę 2 i porównanie) |
| `wyniki_metoda_2/` | 0,416 | `submission_metoda_2.csv`, `oof_metoda_2.csv`, `test_metoda_2_warianty.csv` (oceny test w kilku wariantach) |
| `wyniki_hybryda/` | 0,579 | `submission_hybryda.csv` (połączenie Metod 1 i 2) |
| `wyniki_metoda_3/` | 0,659 | `submission_3.csv`, `oof_metoda_3.csv`; **`cechy_metoda_3_p3.csv`**: 30 cech na rekord, baza dla Metod 4–9 |
| `wyniki_metoda_4/` | 0,608 | `submission_4.csv`, `oof_metoda_4.csv` |
| `wyniki_metoda_5/` | 0,678 | `submission_5.csv`, `oof_metoda_5.csv` |
| `wyniki_metoda_6/` | 0,850 / 0,827 | `submission_6.csv`, `submission_6b.csv` |
| `wyniki_metoda_7/` | 0,851 / 0,851 | `submission_7.csv`, `submission_7b.csv`, `cechy_zamiany_zdjec.csv` |
| `wyniki_metoda_8/` | 0,858 / 0,858 | `submission_8.csv`, `submission_8b.csv`, `cechy_imion.csv` |
| `wyniki_metoda_9/` | 0,859 | `submission_9.csv`, `cechy_grad_web.csv` |

Skrót do uruchamiania w Colabie bez GPU: wrzuć do `Mój dysk/bumas_p3/wyniki_p3` pliki `cechy_metoda_3_p3.csv`, `cechy_imion.csv` i `cechy_grad_web.csv`.

Wyjaśnienie wszystkich metod w prostym języku: `wyjasnienie_metod.html` (kopia także w `../wyjasnienie/`).
