# -*- coding: utf-8 -*-
"""analiz.py — söz–nota hizalaması, dizi dereceleri, çeşni eşleştirmesi.

Hizalama yolları:
  * "lyric" : <lyric><syllabic> etiketleri. Heceler syllabic değerine göre
              kelimeye birleşir; tie ile bağlı ve sözsüz (melizma) notalar
              bir önceki hecenin kelimesine yazılır.
  * "sezgi" : Etiket yoksa. Söz metni verilmişse notalar kelimelere hece
              sayısına göre oransal dağıtılır; verilmemişse notalar uzun nota
              ve ölçü sınırlarından gruplara bölünür.

Dizi derecesi: dizi pesten tize 1'den numaralandırılır. Her nota, karar
perdesine göre koma konumu hesaplanıp dizinin oktav katmanlarındaki en
yakın dereceye oturtulur; oturmama miktarı "sapma" sütununda kalır.

app.py bu modülden şunları bekler:
    nota_tablosu(), cesni_esles(), tema_cesnileri(), hizalama_raporu()
"""

from __future__ import annotations

import math
import re

import pandas as pd

import nazariye

_UNLU = set("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
_KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜÂÎÛçğıöşüâîû]+")


def hece_say(sozcuk: str) -> int:
    return max(1, sum(1 for h in sozcuk if h in _UNLU))


def sozcukler(metin: str) -> list[str]:
    return _KELIME.findall(metin or "")


def _oransal_pay(adet: int, agirliklar: list[int]) -> list[int]:
    if adet <= 0 or not agirliklar:
        return [0] * len(agirliklar)
    ag = [max(1, int(a)) for a in agirliklar]
    toplam = sum(ag)
    ham = [adet * a / toplam for a in ag]
    pay = [int(math.floor(h)) for h in ham]
    kalan = adet - sum(pay)
    if kalan > 0:
        sira = sorted(range(len(ham)), key=lambda i: ham[i] - pay[i], reverse=True)
        for i in sira[:kalan]:
            pay[i] += 1
    return pay


# ------------------------------------------------------------- dizi dereceleri
def derece_tablosu(dizi: list[str]) -> list[tuple[float, str, int, int]]:
    karar = nazariye.koma(dizi[0])
    temel = [nazariye.koma(p) - karar for p in dizi]
    tablo = []
    for kat in (-1, 0, 1, 2):
        for i, (p, k) in enumerate(zip(dizi, temel), start=1):
            tablo.append((k + kat * nazariye.OKTAV, p, i, kat))
    return tablo


def _esle(koma_deger: float, tablo) -> dict:
    en = min(tablo, key=lambda t: abs(t[0] - koma_deger))
    return {"perde": en[1], "derece": en[2], "koma": en[0],
            "sapma": round(koma_deger - en[0], 2)}


# ------------------------------------------------------------------- hizalama
def _lyric_heceler(df: pd.DataFrame) -> list[dict]:
    heceler: list[dict] = []
    for i, r in df.iterrows():
        hece = str(r.get("hece") or "").strip()
        bagli = bool(r.get("bagli"))
        if hece:
            if bagli and heceler:
                heceler[-1]["indeks"].append(i)
                heceler[-1]["metin"] += hece
                heceler[-1]["syllabic"] = str(r.get("syllabic") or
                                              heceler[-1]["syllabic"])
            else:
                heceler.append({"metin": hece, "indeks": [i],
                                "syllabic": str(r.get("syllabic") or "")})
        elif heceler:
            heceler[-1]["indeks"].append(i)
    return heceler


def _lyric_gruplar(df: pd.DataFrame) -> list[tuple[str, list[int]]]:
    gruplar: list[tuple[str, list[int]]] = []
    metin, idx = [], []

    def kapat():
        nonlocal metin, idx
        if metin and idx:
            gruplar.append(("".join(metin), idx))
        metin, idx = [], []

    for h in _lyric_heceler(df):
        parcalar = _KELIME.findall(h["metin"].replace("-", " "))
        if not parcalar:
            continue
        if len(parcalar) > 1:
            kapat()
            paylar = _oransal_pay(len(h["indeks"]), [hece_say(p) for p in parcalar])
            bas = 0
            for p, n in zip(parcalar, paylar):
                if n:
                    gruplar.append((p, h["indeks"][bas:bas + n]))
                bas += n
            continue

        metin.append(parcalar[0])
        idx.extend(h["indeks"])
        if h["syllabic"].lower() in ("", "single", "end", "final"):
            kapat()
    kapat()
    return gruplar


def _sezgi_gruplar(df: pd.DataFrame, sozler: str = "") -> list[tuple[str, list[int]]]:
    indeksler = list(df.index)
    kelimeler = sozcukler(sozler)

    if kelimeler and len(indeksler) >= len(kelimeler):
        paylar = _oransal_pay(len(indeksler), [hece_say(k) for k in kelimeler])
        gruplar, bas = [], 0
        for k, n in zip(kelimeler, paylar):
            if n:
                gruplar.append((k, indeksler[bas:bas + n]))
            bas += n
        return gruplar

    sure = pd.to_numeric(df["sure"], errors="coerce").fillna(0.0)
    esik = max(1.0, 2.0 * float(sure.median()))
    gruplar, tampon = [], []
    for i in indeksler:
        tampon.append(i)
        if float(sure.loc[i]) >= esik:
            gruplar.append((f"grup-{len(gruplar) + 1}", tampon))
            tampon = []
    if tampon:
        gruplar.append((f"grup-{len(gruplar) + 1}", tampon))
    return gruplar


def nota_tablosu(nota, dizi: list[str], yontem: str = "lyric",
                 sozler: str = "") -> pd.DataFrame:
    df = nota["notes"] if isinstance(nota, dict) else nota
    if df is None or len(df) == 0:
        return pd.DataFrame()

    df = df.reset_index(drop=True)
    tablo = derece_tablosu(dizi)
    karar_koma = nazariye.koma(dizi[0])

    var_lyric = ("hece" in df.columns and
                 df["hece"].astype(str).str.strip().any())

    if yontem == "lyric" and var_lyric:
        gruplar, kullanilan = _lyric_gruplar(df), "lyric"
    else:
        gruplar, kullanilan = _sezgi_gruplar(df, sozler), "sezgi"

    satirlar = []
    for kelime, idx in gruplar:
        for i in idx:
            gozlem = float(df.at[i, "koma"]) - karar_koma
            es = _esle(gozlem, tablo)
            satirlar.append({
                "kelime": kelime, "perde": es["perde"], "derece": es["derece"],
                "koma": round(es["koma"], 2),
                "gozlem_koma": round(gozlem, 2), "sapma": es["sapma"],
                "sure": float(df.at[i, "sure"]), "olcu": df.at[i, "olcu"],
                "hizalama": kullanilan,
            })
    return pd.DataFrame(satirlar)


# ------------------------------------------------------------- çeşni eşleştirme
def cesni_esles(perdeler, en_iyi: int = 12) -> list[dict]:
    return nazariye.cesni_esles(perdeler, en_iyi=en_iyi)


def tema_cesnileri(kelime_df: pd.DataFrame, en_iyi: int = 12) -> dict:
    import tema as tema_mod
    if kelime_df is None or kelime_df.empty:
        return {}
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema_mod.tema_bul)
    df = df.explode("tema").dropna(subset=["tema"])
    return {tk: cesni_esles(alt["perde"].tolist(), en_iyi=en_iyi)
            for tk, alt in df.groupby("tema")}


def hizalama_raporu(kelime_df: pd.DataFrame) -> pd.DataFrame:
    if kelime_df is None or kelime_df.empty:
        return pd.DataFrame()
    df = kelime_df.copy()
    df["sapma_abs"] = df["sapma"].abs()
    g = df.groupby("hizalama").agg(
        nota=("perde", "size"),
        farkli_kelime=("kelime", "nunique"),
        ort_sapma=("sapma_abs", "mean"),
        en_buyuk_sapma=("sapma_abs", "max"),
    ).reset_index()
    g["ort_sapma"] = g["ort_sapma"].round(2)
    return g


if __name__ == "__main__":
    for makam in ["Uşşak", "Hüseyni", "Hicaz", "Karcığar", "Çargâh", "Rast"]:
        d = nazariye.dizi(makam)
        print(f"\n{makam}: " + " ".join(f"{i}.{p}" for i, p in enumerate(d, 1)))
        for s in cesni_esles(d, en_iyi=3):
            print(f"   {s['ad']:<20} kök={s['kok']:<12} "
                  f"skor={s['skor']:.2f} kapsam={s['kapsam']:.2f}")