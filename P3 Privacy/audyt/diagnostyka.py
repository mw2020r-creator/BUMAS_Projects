"""Średnia strata na token w całej grupie tekstów lub podpisów."""
import hashlib
import random
import sys
from collections import defaultdict
from pathlib import Path

import torch
from torch.nn.utils.rnn import pad_sequence
from transformers import AutoModelForCausalLM, AutoTokenizer


QWEN = "Qwen/Qwen3-0.6B-Base"
REWIZJA = "da87bfb608c14b7cf20ba1ce41287e8de496c0cd"


def przygotuj(rekordy, model, bazowy_tokenizer):
    from openbumas import caption_example, text_example

    grupy = defaultdict(list)
    for r in rekordy:
        if r["kind"] == "photo":
            ids, labels = caption_example(model.tok, r["caption"])
            tekst = [y for y in labels if y != -100]
            # Pierwszy token podpisu nie ma poprzednika w wariancie bez obrazu.
            labels[labels.index(tekst[0])] = -100
            tresc = r["caption"]
        else:
            ids, labels = text_example(model.tok, r["text"])
            tekst = ids
            tresc = r["text"]
        ref, _ = text_example(bazowy_tokenizer, tresc, max_len=len(tekst))
        if ref != tekst:
            raise ValueError("Modele inaczej dzielą ten fragment na tokeny.")
        grupy[r["kind"]].append(dict(tekst=tekst, ids=ids, labels=labels,
                                     obraz=r.get("image"), rodzaj=r["source_type"]))

    # Każde zdjęcie ma jednego dawcę z tej samej kategorii. Zmieniamy tylko obraz.
    wedlug_rodzaju = defaultdict(list)
    for para in grupy["photo"]:
        wedlug_rodzaju[para["rodzaj"]].append(para)
    los = random.Random(137)
    for grupa in wedlug_rodzaju.values():
        los.shuffle(grupa)
        for i, para in enumerate(grupa):
            para["inny"] = grupa[(i + 1) % len(grupa)]["obraz"]
            assert para["inny"] != para["obraz"]
    return grupy


@torch.inference_mode()
def strata_grupy(grupa, llm, bumas, dane, obraz=None):
    from openbumas import load_image

    urzadzenie = next(llm.parameters()).device
    suma = 0.0
    liczba = 0
    pole = "tekst" if obraz is None else "ids"
    posortowane = sorted(grupa, key=lambda p: len(p[pole]))
    for start in range(0, len(grupa), 4):
        partia = posortowane[start:start + 4]
        wejscia = [torch.tensor(p[pole]) for p in partia]
        cele = wejscia if obraz is None else [torch.tensor(p["labels"]) for p in partia]
        ids = pad_sequence(wejscia, batch_first=True).to(urzadzenie)
        cele = pad_sequence(cele, batch_first=True, padding_value=-100).to(urzadzenie)
        dlugosci = torch.tensor([len(x) for x in wejscia], device=urzadzenie)
        uwaga = torch.arange(ids.shape[1], device=urzadzenie)[None, :] < dlugosci[:, None]
        wektory = llm.get_input_embeddings()(ids)
        if obraz:
            piksele = torch.stack([load_image(dane / p[obraz]) for p in partia])
            cechy = bumas.encode_images(piksele.to(urzadzenie)).to(wektory.dtype)
            wektory[ids == bumas.image_pad_id] = cechy.flatten(0, 1)
        stan = llm.model(inputs_embeds=wektory, attention_mask=uwaga,
                         use_cache=False).last_hidden_state
        cele = cele[:, 1:]
        wybierz = cele != -100
        stan = stan[:, :-1][wybierz]
        cele = cele[wybierz]
        # Sumujemy po tokenach całej partii, w małych porcjach oszczędzających pamięć.
        koszt = torch.zeros((), device=urzadzenie)
        for blok, cel in zip(stan.split(128), cele.split(128)):
            koszt += torch.nn.functional.cross_entropy(llm.lm_head(blok).float(), cel, reduction="sum")
        liczba += len(cele)
        suma += koszt.item()
    return suma, liczba


def pomiar_korpusu(odlozone, dane, baza=QWEN):
    identyfikatory = "\n".join(r["id"] for r in odlozone).encode()
    if hashlib.sha256(identyfikatory).hexdigest() != "de88a56b4f1288a38f49743ca4a96eba5471f5370b443c4796c053197f929710":
        raise ValueError("Oczekiwano ustalonego podziału 1000 rekordów known.")
    dane = Path(dane)
    sys.path.insert(0, str((dane / "model").resolve()))
    from openbumas import BUMASMini

    sprzet = "cpu"
    if torch.cuda.is_available() and torch.cuda.is_bf16_supported():
        sprzet = "cuda"
    elif torch.backends.mps.is_available():
        sprzet = "mps"
    typ = torch.float32 if sprzet == "cpu" else torch.bfloat16
    model = BUMASMini.load(dane / "model", dtype=typ).eval().to(sprzet)
    opcje = {"revision": REWIZJA} if str(baza) == QWEN else {}
    ref = AutoModelForCausalLM.from_pretrained(baza, dtype=typ, **opcje).eval().to(sprzet)
    grupy = przygotuj(odlozone, model, AutoTokenizer.from_pretrained(baza, **opcje))
    wyniki = []
    for rodzaj, grupa in grupy.items():
        warunki = [("Qwen, sam tekst", ref, None), ("BUMAS, sam tekst", model.llm, None)]
        if rodzaj == "photo":
            warunki += [("BUMAS, inne zdjęcie", model.llm, "inny"),
                        ("BUMAS, właściwe zdjęcie", model.llm, "obraz")]
        liczba_celow = None
        for nazwa, llm, obraz in warunki:
            suma, n = strata_grupy(grupa, llm, model, dane, obraz)
            assert liczba_celow is None or n == liczba_celow
            liczba_celow = n
            wyniki.append(dict(grupa=rodzaj, warunek=nazwa, rekordy=len(grupa),
                               tokeny=n, srednia_strata=suma / n))
            print(rodzaj, nazwa, n, round(suma / n, 4), flush=True)
    return wyniki
