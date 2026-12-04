"""Porównanie dwóch sposobów potwierdzenia pochodzenia przy znanym rejestrze.

Rejestr jest symulowany z jawnych etykiet known. Eksperyment mierzy dostępność
dowodów. Skrypt nie potrzebuje wag BUMAS-mini ani pliku test.jsonl.
"""
import argparse
import csv
import hashlib
from itertools import groupby
from pathlib import Path
from random import Random

import matplotlib.pyplot as plt

from profil import rekordy, tabela


def odcisk(r, dane):
    """Każde pole poprzedza długość w bajtach. Podpis i obraz tworzą jedną parę."""
    pola = [r["kind"].encode()]
    if r["kind"] == "photo":
        pola.extend([r["caption"].encode(), (dane / r["image"]).read_bytes()])
    else:
        pola.append(r["text"].encode())
    h = hashlib.sha256()
    for pole in pola:
        h.update(len(pole).to_bytes(8, "big"))
        h.update(pole)
    return h.digest()


def przy_pieciu_procentach(oceny, etykiety):
    """Ostatni dozwolony próg. Każdy remis przesuwamy w całości."""
    pozytywy = sum(etykiety)
    negatywy = len(etykiety) - pozytywy
    if not pozytywy or not negatywy:
        raise ValueError("Potrzebne są obie klasy.")
    pary = sorted(zip(oceny, etykiety, strict=True), key=lambda p: -p[0])
    tp = fp = 0
    for _, grupa in groupby(pary, key=lambda p: p[0]):
        klasa = [y for _, y in grupa]
        trafienia = sum(klasa)
        bledy = len(klasa) - trafienia
        if (fp + bledy) * 20 > negatywy:
            break
        tp += trafienia
        fp += bledy
    return tp, fp, tp / pozytywy, fp / negatywy


def porownaj(dane, wyniki):
    known = rekordy(dane / "known.jsonl")
    wlasciciele = {w["source"] for w in tabela(dane / "sources.csv")}
    etykiety = [r["member"] for r in known]
    odciski = [odcisk(r, dane) for r in known]

    # W prawdziwym audycie obie kolumny musiałyby pochodzić z dziennika
    # faktycznie przetworzonych przykładów. Tutaj odtwarzamy go na potrzeby próby.
    rejestr_tresci = {h for r, h in zip(known, odciski) if r["member"] == 1}
    rejestr_wersji = {r["id"] for r in known if r["member"] == 1}
    wynik = []

    def dodaj(scenariusz, metoda, oceny):
        tp, fp, tpr, fpr = przy_pieciu_procentach(oceny, etykiety)
        wynik.append(dict(scenariusz=scenariusz, metoda=metoda, tp=tp, fp=fp, tpr=tpr, fpr=fpr))

    for pelny in [True, False]:
        scenariusz = "Pełna dokumentacja" if pelny else "Częściowa dokumentacja"
        z_tresci, z_id = [], []
        for r, h in zip(known, odciski):
            ma_plik = pelny or r["kind"] == "text"
            ma_pokwitowanie = pelny or r["source"] in wlasciciele
            z_tresci.append(ma_plik and h in rejestr_tresci)
            z_id.append(ma_pokwitowanie and r["id"] in rejestr_wersji)
        dodaj(scenariusz, "A. Odcisk treści", z_tresci)
        dodaj(scenariusz, "B. ID wersji", z_id)
        dodaj(scenariusz, "A lub B", [a or b for a, b in zip(z_tresci, z_id)])

    los = Random(2026)
    dodaj("Kontrola metryki", "Same zera", [0] * len(known))
    dodaj("Kontrola metryki", "Losowanie", [los.random() for _ in known])
    wyniki.mkdir(exist_ok=True, parents=True)
    with (wyniki / "rejestr.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(wynik[0]))
        out.writeheader()
        out.writerows(wynik)

    wybrane = [w for w in wynik if w["scenariusz"] == "Częściowa dokumentacja"]
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    slupki = ax.barh([w["metoda"] for w in wybrane],
                     [100 * w["tpr"] for w in wybrane], color=["#195b76", "#b26415", "#24745b"])
    etyk = [f'{w["tpr"]:.1%}  ({w["tp"]}/{sum(etykiety)})'.replace(".", ",") for w in wybrane]
    ax.bar_label(slupki, labels=etyk, label_type="edge", padding=5)
    ax.set_xlim(0, 115)
    ax.set_xticks(range(0, 101, 20))
    ax.invert_yaxis()
    ax.set_title("Ile rekordów można potwierdzić przy częściowej dokumentacji?", loc="left")
    ax.set_xlabel("Odsetek potwierdzonych wśród użytych w treningu (%)")
    fig.savefig(wyniki / "potwierdzenia.png", dpi=160)
    plt.close(fig)
    for w in wynik:
        print(w["scenariusz"], w["metoda"], "TP:", w["tp"], "FP:", w["fp"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dane", type=Path, default=Path("p3_student"))
    parser.add_argument("--wyniki", type=Path, default=Path("audyt/wyniki"))
    args = parser.parse_args()
    porownaj(args.dane, args.wyniki)
