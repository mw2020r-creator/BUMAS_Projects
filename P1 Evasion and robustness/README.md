# P1 „Ukryta łatka” — Secret Lovers

Wykrywanie prostokątnej łatki adversarialnej na obrazkach 64×64 (Tiny ImageNet, ResNet-18).
Dla każdego obrazka testowego zgłaszamy ramkę łatki albo `0,0,0,0`.

## Zawartość

| plik / folder | co to jest |
|---|---|
| `BUMAS_P1_rozwiazanie.ipynb` | **oficjalne rozwiązanie**: Część I (analiza danych), Część II (rozwiązanie), raport; zapisuje `zgloszenie.csv` |
| `zgloszenie.csv` | zgłoszenie v4_OP (średnia map sieci O i P): 3938 ramek, 1062 odpowiedzi `0,0,0,0` |
| `zgloszenia_v5/` | trzy wysłane warianty v5 (CSV, kalibracje, opisy) |
| `BUMAS_P1_analysis_PL.ipynb` | analiza danych Moniki (źródło Części I) |
| `dla_zespolu/` | notatnik z wyjaśnieniami krok po kroku, dziennik eksperymentów (`DZIENNIK.md`), interaktywna strona z opisem rozwiązania |
| `data/p1_student/` | dane i model od organizatorów |
| `wyniki_posrednie/cache/` | wagi sieci, zapisana decyzja (`decyzja.json`), podział walidacyjny, zbiory syntetyczne |
| `ZADANIE.md` | treść zadania |

`dla_zespolu/` jest tylko dla zespołu; oficjalny notatnik o nim nie wspomina.

## Środowisko

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Notatnik otwieramy w Jupyterze albo VS Code z jądrem z `.venv`. Działa na MPS (Mac), CUDA albo CPU.

## Uruchomienie

```bash
.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 BUMAS_P1_rozwiazanie.ipynb
```

- **Pierwsze uruchomienie po sklonowaniu** liczy mapy occlusion i integrated gradients dla treningu, testu i `syn_hard_val`
  (ok. 1 h 45 min na Macu z MPS) i zapisuje je w `wyniki_posrednie/cache/`. Map nie ma w repozytorium:
  razem mają ok. 1,2 GB, a dwie są większe niż limit GitHuba. Kolejne uruchomienia trwają kilka minut.
- Wagi sieci i decyzja są w repozytorium, więc notatnik niczego nie uczy. Mapy liczone na GPU mogą się minimalnie różnić
  od oryginalnych, więc `zgloszenie.csv` może się różnić w pojedynczych ramkach; komórka zgłoszenia wypisuje SHA-256
  i mówi, czy plik jest zgodny z zapisanym zgłoszeniem.
- Zbiory syntetyczne są w repozytorium, bo kod nie odtworzy ich bit w bit (`syn_std_val` powstał starszą wersją generatora,
  a ataki na GPU nie są w pełni deterministyczne).
- `UCZ_OD_NOWA = True` w sekcji „model” wymusza ponowne uczenie sieci (ok. 2,3 h, dodatkowo mapy zbiorów uczących).

## Warianty v5

W komórce zgłoszenia ustaw `DECYZJA = ROOT / "zgloszenia_v5" / "kalibracja_v5_….json"`; notatnik zapisze wtedy
zgłoszenie tego wariantu jako `zgloszenie.csv`. Opisy wariantów: `zgloszenia_v5/OPISY_ZGLOSZEN.txt`.

## Nowe dane testowe

Mapy testu są zapisywane w cache pod nazwą „test”. Po podmianie obrazków testowych usuń
`wyniki_posrednie/cache/mapy_v2_test.pt` i `wyniki_posrednie/cache/occl_*_test.pt`, inaczej notatnik użyje starych map.
