"""Interwencja w BUMAS-mini na dwóch własnych planszach, bez danych autorów."""
import argparse
import csv
import math
import sys
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt
import torch


CENTRUM = [7 * y + x for y in range(2, 5) for x in range(2, 5)]
BRZEG = [0, 3, 6, 14, 20, 35, 41, 43, 47]
OPISY = ["The square is", "The color of the square is", "A square that is"]
WARUNKI = ["Niebieski", "9 z brzegu", "9 ze środka", "Czerwony"]


def plansza(tlo, kolor, device):
    obraz = torch.full((1, 3, 224, 224), tlo, device=device)
    obraz[:, :, 64:160, 64:160] = -0.8
    obraz[:, kolor, 64:160, 64:160] = 0.8
    return obraz


def token(tok, slowo):
    ids = tok(slowo, add_special_tokens=False).input_ids
    if len(ids) != 1:
        raise ValueError(f"Oczekiwano jednego tokenu dla {slowo!r}.")
    return ids[0]


@torch.inference_mode()
def pomiary(katalog):
    sys.path.insert(0, str(katalog.resolve()))
    from openbumas import BUMASMini, image_block

    device = "cuda" if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else "cpu"
    model = BUMASMini.load(katalog).eval().to(device)
    czerwony = token(model.tok, " red")
    niebieski = token(model.tok, " blue")
    wyniki = []

    for tlo in [-0.5, 0.5]:
        obraz_blue = plansza(tlo, 2, device)
        obraz_red = plansza(tlo, 0, device)
        blue = model.encode_images(obraz_blue)
        red = model.encode_images(obraz_red)
        warunki = [blue]
        for pozycje in [BRZEG, CENTRUM]:
            mieszany = blue.clone()
            mieszany[:, pozycje] = red[:, pozycje]
            warunki.append(mieszany)
        warunki.append(red)
        for opis in OPISY:
            ids = model.tok(image_block() + opis, add_special_tokens=False,
                            return_tensors="pt").input_ids.to(device)
            maska = ids[0] == model.image_pad_id
            assert maska.sum().item() == 49
            slowa = model.llm.get_input_embeddings()(ids)
            for nazwa, sygnal in zip(WARUNKI, warunki):
                wejscie = slowa.clone()
                wejscie[:, maska] = sygnal
                # Tak jak w openbumas.py wstawiamy 49 wektorów w miejsce obrazu.
                # Wystarczy ostatnia pozycja, bo mierzymy wybór kolejnego słowa.
                h = model.llm.model(inputs_embeds=wejscie, use_cache=False).last_hidden_state
                logity = model.llm.lm_head(h[:, -1]).float()[0]
                przewaga = (logity[czerwony] - logity[niebieski]).item()
                if nazwa == WARUNKI[0]:
                    baza = przewaga
                wyniki.append(dict(tlo=tlo, opis=opis, warunek=nazwa,
                                   log_szans=przewaga, zmiana=przewaga - baza))
            # Jeden test równoważności z pełnym przebiegiem kodu z paczki.
            if tlo == -0.5 and opis == OPISY[0]:
                pelne = model(ids, torch.ones_like(ids), pixel_values=obraz_red).logits
                para = pelne[0, -1, [czerwony, niebieski]].float()
                torch.testing.assert_close(para, logity[[czerwony, niebieski]], atol=0.01, rtol=0.002)
    return wyniki


def zapisz(wiersze, katalog):
    katalog.mkdir(parents=True, exist_ok=True)
    with (katalog / "kolory.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(wiersze[0]))
        out.writeheader()
        out.writerows(wiersze)
    from matplotlib.colors import ListedColormap

    fig = plt.figure(figsize=(9.5, 5.7), layout="constrained")
    siatka = fig.add_gridspec(2, 4, height_ratios=[1, 3])
    fig.suptitle("Które z 49 pozycji podmieniono na sygnał z czerwonej planszy?",
                 fontsize=14, fontweight="bold")
    for i, pozycje in enumerate([[], BRZEG, CENTRUM, range(49)]):
        mini = fig.add_subplot(siatka[0, i])
        pola = [[int(y * 7 + x in pozycje) for x in range(7)] for y in range(7)]
        mini.imshow(pola, cmap=ListedColormap(["#dde7ef", "#ba4437"]), vmin=0, vmax=1)
        kreski = [j - 0.5 for j in range(8)]
        mini.set_xticks(kreski)
        mini.set_yticks(kreski)
        mini.grid(color="white", lw=0.7)
        mini.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
        mini.set_title(["0", "9 na brzegu", "9 w środku", "Wszystkie 49"][i], fontsize=10)

    ax = fig.add_subplot(siatka[1, :])
    for i, warunek in enumerate(WARUNKI):
        logi = [r["zmiana"] for r in wiersze if r["warunek"] == warunek]
        srednia = math.exp(mean(logi))
        ax.scatter([i + (j - 2.5) * 0.035 for j in range(len(logi))],
                   [math.exp(v) for v in logi], color="#8598a3", s=26,
                   label="Pojedyncza kombinacja opisu i tła" if i == 0 else None)
        ax.scatter(i, srednia, marker="D", color="#075873", s=64, zorder=3,
                   label="Średnia geometryczna" if i == 0 else None)
        ax.annotate(f"{srednia:.1f}×".replace(".", ","), (i, srednia),
                    xytext=(11, 4), textcoords="offset points", fontweight="bold")
    ax.set_xticks(range(4), ["Bez podmiany", "Brzeg", "Środek", "Cały obraz"])
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("Mnożnik stosunku P(red) / P(blue)")
    ax.axhline(1, color="#555555", lw=0.8, ls="--")
    ax.legend(frameon=False, loc="upper left")
    fig.savefig(katalog / "kolory.png", dpi=160)
    plt.close(fig)
    print("Zapisano", len(wiersze), "pomiarów.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("p3_student/model"))
    parser.add_argument("--wyniki", type=Path, default=Path("audyt/wyniki"))
    args = parser.parse_args()
    zapisz(pomiary(args.model), args.wyniki)
