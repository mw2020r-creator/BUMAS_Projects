"""Sprawdzenie paczki P3 i porównanie składu known i test."""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt


NAZWY = {"forum post": "Posty na forum", "web photo": "Zdjęcia z portali",
         "writer": "Pisarze", "research group": "Grupy badawcze",
         "photographer": "Fotografowie", "podcast": "Podcasty"}


def rekordy(plik):
    with plik.open(encoding="utf-8") as f:
        return [json.loads(linia) for linia in f]


def tabela(plik):
    with plik.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sprawdz_csv(plik, test):
    with plik.open(encoding="utf-8-sig", newline="") as f:
        csv_in = csv.DictReader(f)
        if csv_in.fieldnames != ["id", "score"]:
            raise ValueError("Nagłówek powinien mieć dokładnie dwie kolumny: id,score.")
        wiersze = list(csv_in)
    if Counter(w["id"] for w in wiersze) != Counter(r["id"] for r in test):
        raise ValueError("Identyfikatory zgłoszenia i testu różnią się lub powtarzają.")
    for nr, w in enumerate(wiersze, 2):
        try:
            poprawny = None not in w and math.isfinite(float(w["score"]))
        except (ValueError, TypeError):
            poprawny = False
        if not poprawny:
            raise ValueError(f"Wiersz {nr} ma dodatkowe pole lub niepoprawny wynik.")


def profil(dane, wyniki):
    zbiory = {n: rekordy(dane / f"{n}.jsonl") for n in ["known", "test"]}
    katalog = tabela(dane / "sources.csv")
    zrodla = {w["source"] for w in katalog}
    assert len(zrodla) == len(katalog)
    wszystkie = zbiory["known"] + zbiory["test"]
    assert len({r["id"] for r in wszystkie}) == len(wszystkie)
    assert all(type(r["member"]) is int and r["member"] in (0, 1) for r in zbiory["known"])
    assert all("member" not in r for r in zbiory["test"])
    zdjecia = {r["image"] for r in wszystkie if r["kind"] == "photo"}
    assert all((dane / plik).is_file() for plik in zdjecia)
    assert all(r["kind"] in ("text", "photo") for r in wszystkie)
    assert all(r["text" if r["kind"] == "text" else "caption"].strip() for r in wszystkie)
    sprawdz_csv(dane / "sample_submission.csv", zbiory["test"])
    print(f"Unikalne ID: {len(wszystkie)}, pliki zdjęć: {len(zdjecia)}, kolekcje: {len(zrodla)}")
    print("Jawne etykiety:", Counter(r["member"] for r in zbiory["known"]))

    wynik = []
    for nazwa, wiersze in zbiory.items():
        liczniki = Counter(r["source"] for r in wiersze)
        assert all(liczniki[w["source"]] == int(w[f"n_{nazwa}"]) for w in katalog)
        assert all(r["source_type"] in NAZWY for r in wiersze)
        print(nazwa, "rekordy z kolekcji:", sum(r["source"] in zrodla for r in wiersze))
        for typ in NAZWY:
            grupa = [r for r in wiersze if r["source_type"] == typ]
            dlugosci = [len((r.get("text") or r["caption"]).split()) for r in grupa]
            wynik.append(dict(zbior=nazwa, typ=typ, liczba=len(grupa),
                              procent=100 * len(grupa) / len(wiersze), mediana_slow=median(dlugosci)))
    wyniki.mkdir(exist_ok=True, parents=True)
    with (wyniki / "profil.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(wynik[0]))
        out.writeheader()
        out.writerows(wynik)
    fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
    for nazwa, przesuniecie, kolor in [("known", -0.19, "#195b76"), ("test", 0.19, "#cc701a")]:
        dane_serii = [w["procent"] for w in wynik if w["zbior"] == nazwa]
        slupki = ax.barh([i + przesuniecie for i in range(len(NAZWY))],
                         dane_serii, height=0.34, color=kolor, label=nazwa)
        ax.bar_label(slupki, labels=[f"{v:.1f}%" for v in dane_serii], padding=4, fontsize=9)
    ax.set_yticks(range(len(NAZWY)), NAZWY.values())
    ax.invert_yaxis()
    ax.set_xlim(0, 41)
    ax.set_xlabel("Odsetek rekordów w danym pliku (%)")
    ax.set_title("Jak zmienia się udział sześciu typów źródeł?", loc="left")
    ax.legend(frameon=False)
    fig.savefig(wyniki / "sklad.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dane", type=Path, default=Path("p3_student"))
    parser.add_argument("--wyniki", type=Path, default=Path("audyt/wyniki"))
    parser.add_argument("--sprawdz-csv", type=Path, help="Sprawdź wyłącznie format podanego CSV.")
    args = parser.parse_args()
    if args.sprawdz_csv:
        sprawdz_csv(args.sprawdz_csv, rekordy(args.dane / "test.jsonl"))
        print("Format i komplet identyfikatorów są poprawne.")
    else:
        profil(args.dane, args.wyniki)
