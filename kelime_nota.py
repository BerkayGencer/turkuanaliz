# -*- coding: utf-8 -*-
"""kelime_nota.py — kelime düzeyinde dizi derecesi ve dörtlü/beşli tespiti.

Ortalama tek biçimde alınır: nota süreleri ağırlık olarak kullanılır ve
toplam süreye bölünür. Böylece aynı ezgi sekizliklerle de dörtlüklerle de
yazılsa sayı değişmez.

Derece karar perdesinden (1) başlar ve oktav boyunca sürer. Her notanın
porte yazımındaki adı da gösterilir, çünkü halk müziği notaları kuramsal
perde adıyla değil porte adıyla yazılır (Hüseyni'de Segâh = Si bemol).
"""

from __future__ import annotations

import pandas as pd

import analiz
import nazariye

_TIP_AGIRLIK = {
    "breve": 8.0, "whole": 4.0, "half": 2.0, "quarter": 1.0, "eighth": 0.5,
    "16th": 0.25, "32nd": 0.125, "64th": 0.0625,
}

EN_AZ_PERDE = 3      # çeşni kararı için en az farklı perde
EN_AZ_ISABET = 3     # çeşninin gözlemde bulunması gereken en az perdesi
ESIK_SAPMA = 1.5     # bu komanın üstündeki sapma "diziye oturmuyor" sayılır


def agirliklar(df: pd.DataFrame) -> list:
    """Nota süreleri, 4'lük birim cinsinden."""
    tipler = [str(t or "").strip().lower()
              for t in (df["tur"] if "tur" in df.columns else [""] * len(df))]
    if sum(1 for t in tipler if t in _TIP_AGIRLIK) >= max(1, len(tipler) // 2):
        return [_TIP_AGIRLIK.get(t, 1.0) for t in tipler]

    sure = pd.to_numeric(df["sure"], errors="coerce").fillna(0.0)
    pozitif = sure[sure > 0]
    olcek = float(pozitif.median()) if len(pozitif) else 1.0
    olcek = olcek or 1.0
    return [max(0.0625, float(s) / olcek) if s > 0 else 0.0 for s in sure]


def derece_tablosu(dizi: list) -> list:
    """(karardan koma, perde, sürekli derece, oktav içi derece)."""
    karar = nazariye.koma(dizi[0])
    periyot = max(1, len(dizi) - 1)
    tablo = []
    for kat in (-2, -1, 0, 1, 2):
        for i, p in enumerate(dizi, start=1):
            tablo.append((nazariye.koma(p) - karar + kat * nazariye.OKTAV,
                          p, i + periyot * kat, i))
    return tablo


def esle(koma_deger: float, tablo: list) -> dict:
    en = min(tablo, key=lambda t: abs(t[0] - koma_deger))
    return {"perde": en[1], "derece": en[2], "oktav_ici": en[3],
            "koma": en[0], "sapma": round(koma_deger - en[0], 2),
            "yazim": nazariye.yazim_adi(en[1])}


def perde_adi(goreli_koma: float) -> str:
    ad, _, _ = nazariye._en_yakin(float(goreli_koma) % nazariye.OKTAV)
    return ad


def yazim_adi(goreli_koma: float) -> str:
    return nazariye.yazim_adi(perde_adi(goreli_koma))


def cesni_adaylari(goreli_komalar, en_iyi: int = 3) -> list:
    """Gözlenen perdelere oturan dörtlü / beşli adayları."""
    gozlem = {round(float(x) % nazariye.OKTAV, 2) for x in goreli_komalar}
    if len(gozlem) < EN_AZ_PERDE:
        return []

    adaylar = []
    for c in nazariye.CESNILER:
        for kok in sorted(gozlem):
            x, kume = kok, {round(kok % nazariye.OKTAV, 2)}
            for a in c["aralik"]:
                x += a
                kume.add(round(x % nazariye.OKTAV, 2))
            isabet = len(kume & gozlem)
            if isabet < EN_AZ_ISABET:
                continue
            adaylar.append({
                "Çeşni": c["ad"], "Tip": c["tip"],
                "Kök": perde_adi(kok),
                "Perdeler": " – ".join(
                    perde_adi(kok + sum(c["aralik"][:i]))
                    for i in range(len(c["aralik"]) + 1)),
                "İsabet": isabet,
                "Skor": round(isabet / len(kume), 2),
                "Kapsam": round(isabet / len(gozlem), 2),
            })

    adaylar.sort(key=lambda r: (-r["Kapsam"], -r["Skor"], -r["İsabet"]))
    return adaylar[:en_iyi]


def kelime_tablosu(nota, dizi: list, sozler: str = "",
                   yontem: str = "lyric", pencere: int = 5) -> pd.DataFrame:
    df = nota["notes"] if isinstance(nota, dict) else nota
    if df is None or len(df) == 0:
        return pd.DataFrame()
    df = df.reset_index(drop=True)
    if "tur" not in df.columns:
        df["tur"] = ""

    w = agirliklar(df)
    tablo = derece_tablosu(dizi)
    karar = nazariye.koma(dizi[0])

    var_lyric = ("hece" in df.columns
                 and df["hece"].astype(str).str.strip().any())
    if yontem == "lyric" and var_lyric:
        gruplar, kullanilan = analiz._lyric_gruplar(df), "lyric"
    else:
        gruplar, kullanilan = analiz._sezgi_gruplar(df, sozler), "sezgi"

    satirlar_ = []
    for kelime, idx in gruplar:
        idx = [i for i in idx if i in df.index]
        if not idx:
            continue

        goreli = [float(df.at[i, "koma"]) - karar for i in idx]
        eslesen = [esle(x, tablo) for x in goreli]
        dereceler = [e["derece"] for e in eslesen]
        agirlik = [w[i] for i in idx]
        n = len(idx)
        toplam = sum(agirlik) or 1.0
        tek_sapma = max(abs(e["sapma"]) for e in eslesen)

        aday = cesni_adaylari(goreli)
        cevre = list(range(max(0, min(idx) - pencere),
                           min(len(df), max(idx) + pencere + 1)))
        cevre_aday = cesni_adaylari([float(df.at[i, "koma"]) - karar
                                     for i in cevre])

        satirlar_.append({
            "Kelime": kelime,
            "Nota": n,
            "Yazım": " – ".join(e["yazim"] for e in eslesen),
            "Perdeler": " – ".join(e["perde"] for e in eslesen),
            "Dereceler": " – ".join(f"{d:g}" for d in dereceler),
            "Süre (4'lük)": round(toplam, 2),
            "Ortalama derece": round(
                sum(a * d for a, d in zip(agirlik, dereceler)) / toplam, 2),
            "En alt": min(dereceler),
            "En üst": max(dereceler),
            "Yayılım": max(dereceler) - min(dereceler),
            "Sapma": round(tek_sapma, 2),
            "Uyarı": "diziye oturmuyor" if tek_sapma > ESIK_SAPMA else "",
            "Çeşni": aday[0]["Çeşni"] if aday else "belirsiz",
            "Çeşni kökü": aday[0]["Kök"] if aday else "—",
            "Kapsam": aday[0]["Kapsam"] if aday else 0.0,
            "Pencere çeşnisi": cevre_aday[0]["Çeşni"] if cevre_aday else "—",
            "Pencere kökü": cevre_aday[0]["Kök"] if cevre_aday else "—",
            "Hizalama": kullanilan,
        })
    return pd.DataFrame(satirlar_)


def nota_dokumu(nota, dizi: list) -> pd.DataFrame:
    """Nota nota: yazım adı, kuramsal perde, derece, süre, sapma."""
    df = nota["notes"] if isinstance(nota, dict) else nota
    if df is None or len(df) == 0:
        return pd.DataFrame()
    df = df.reset_index(drop=True)
    if "tur" not in df.columns:
        df["tur"] = ""

    w = agirliklar(df)
    tablo = derece_tablosu(dizi)
    karar = nazariye.koma(dizi[0])

    satirlar_ = []
    for i in range(len(df)):
        e = esle(float(df.at[i, "koma"]) - karar, tablo)
        satirlar_.append({
            "Sıra": i + 1, "Ölçü": df.at[i, "olcu"],
            "Yazım": e["yazim"], "Perde": e["perde"], "Derece": e["derece"],
            "Süre (4'lük)": round(w[i], 2),
            "Hece": df.at[i, "hece"] if "hece" in df.columns else "",
            "Sapma (koma)": e["sapma"],
        })
    return pd.DataFrame(satirlar_)


def cesni_dagilimi(kelime_df: pd.DataFrame) -> pd.DataFrame:
    if kelime_df is None or kelime_df.empty:
        return pd.DataFrame()
    g = (kelime_df.groupby(["Çeşni", "Çeşni kökü"])
         .agg(Kelime=("Kelime", "size"),
              Ort_kapsam=("Kapsam", "mean"),
              Ort_derece=("Ortalama derece", "mean"))
         .reset_index())
    g["Ort_kapsam"] = g["Ort_kapsam"].round(2)
    g["Ort_derece"] = g["Ort_derece"].round(2)
    return g.sort_values("Kelime", ascending=False)