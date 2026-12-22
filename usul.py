# -*- coding: utf-8 -*-
"""usul.py — MusicXML'den ölçü ve zaman imi çıkarımı.

Ayrımın ölçütü usuldür: usulü belirgin olan ezgi kırık hava, usulsüz
(serbest ritimli) ezgi uzun havadır. Karar yalnızca nota metnindeki ölçü
çizgileri ve zaman imlerinden çıkarılır. Bu dosya bir denetim aracıdır:
usulle etiketlenen bir notanın gerçekten düzenli ölçülü yazılıp yazılmadığını
gösterir.
"""

from __future__ import annotations

import statistics
import xml.etree.ElementTree as ET
from collections import Counter

import pandas as pd

from musicxml import _cocuk, _metin, _xml_baytlari, _yerel

# Zaman imi karşılıkları yerleşik kabullerdir; kaynakla karşılaştırılmadan
# makaleye sayı olarak aktarılmamalıdır.
DOGRULANDI = False

USULLER: dict[str, dict] = {
    "2/4": {"ad": "Nim Sofyan", "vurus": 2, "kirilma": "2",
            "dogrulandi": True},
    "4/4": {"ad": "Sofyan", "vurus": 4, "kirilma": "2+2",
            "dogrulandi": True},
    "5/8": {"ad": "Türk Aksağı", "vurus": 5, "kirilma": "2+3",
            "dogrulandi": False},
    "6/8": {"ad": "Yürük Semai", "vurus": 6, "kirilma": "2+2+2",
            "dogrulandi": False},
    "7/8": {"ad": "Devri Turan", "vurus": 7, "kirilma": "2+2+3",
            "dogrulandi": False},
    "8/8": {"ad": "Düyek", "vurus": 8, "kirilma": "4+4",
            "dogrulandi": False},
    "9/8": {"ad": "Aksak", "vurus": 9, "kirilma": "2+2+2+3",
            "dogrulandi": True},
    "10/8": {"ad": "Curcuna", "vurus": 10, "kirilma": "3+2+2+3",
             "dogrulandi": False},
    "12/8": {"ad": "Frenkçin", "vurus": 12, "kirilma": "4+4+4",
             "dogrulandi": False},
}

_ESIK_CV = 0.05          # kırık hava: ölçü uzunluğu değişim katsayısı üst sınırı
_ESIK_CV_UZUN = 0.10     # uzun hava: alt sınır
_ESIK_SAPMA = 0.25       # ölçünün baskın uzunluktan sapma eşiği
_ESIK_SAPMA_PAYI = 0.20  # saptığı kabul edilen ölçü oranı
_ESIK_UZUN_NOTA = 2.0    # vuruş cinsinden "uzun nota"
_ESIK_UZUN_PAYI = 0.30


def _bolum(olcu, devam: float) -> float:
    """<divisions> değeri: bir vuruşun kaç birime bölündüğü."""
    at = _cocuk(olcu, "attributes")
    if at is None:
        return devam
    ham = _metin(at, "divisions", "")
    if not ham:
        return devam
    try:
        d = float(ham)
    except ValueError:
        return devam
    return d if d > 0 else devam


def _zaman_imi(olcu, devam: str) -> str:
    at = _cocuk(olcu, "attributes")
    if at is None:
        return devam
    im = _cocuk(at, "time")
    if im is None:
        return devam
    ham = _metin(im, "beats", "")
    tip = _metin(im, "beat-type", "")
    if not ham or not tip:
        return devam
    try:
        pay = sum(int(float(b)) for b in ham.split("+") if b.strip())
    except ValueError:
        return devam
    return "%d/%s" % (pay, tip.strip())


def _olcu_olc(olcu, bolum: float):
    """Bir ölçünün vuruş cinsinden uzunluğu, nota sayısı ve nota süreleri."""
    konum = 0.0
    en = 0.0
    nota = 0
    sureler = []
    for e in olcu:
        ad = _yerel(e.tag)
        if ad == "note":
            if _cocuk(e, "grace") is not None:
                continue
            try:
                d = float(_metin(e, "duration", "0") or 0)
            except ValueError:
                d = 0.0
            if _cocuk(e, "chord") is None:
                konum += d
                en = max(en, konum)
                if _cocuk(e, "rest") is None and d > 0:
                    sureler.append(d / bolum)
                if _cocuk(e, "rest") is None:
                    nota += 1
        elif ad == "backup":
            try:
                konum -= float(_metin(e, "duration", "0") or 0)
            except ValueError:
                pass
        elif ad == "forward":
            try:
                konum += float(_metin(e, "duration", "0") or 0)
            except ValueError:
                pass
            en = max(en, konum)
    return (en / bolum if bolum else 0.0), nota, sureler


def _part_sec(partlar) -> int:
    en_iyi, en_cok = 0, -1
    for i, p in enumerate(partlar):
        adet = sum(1 for e in p.iter() if _yerel(e.tag) == "note")
        if adet > en_cok:
            en_cok, en_iyi = adet, i
    return en_iyi


def coz(kaynak) -> dict:
    """Dosyayı ölçü ölçü okur.

    Dönen sözlük: 'tablo' (DataFrame), 'sureler' (vuruş cinsinden nota
    süreleri), 'uyarilar' (liste).
    """
    kok = ET.fromstring(_xml_baytlari(kaynak))
    partlar = [e for e in kok if _yerel(e.tag) == "part"]
    uyarilar: list[str] = []
    if not partlar:
        sahte = ET.Element("part")
        for m in [e for e in kok.iter() if _yerel(e.tag) == "measure"]:
            sahte.append(m)
        partlar = [sahte]
        uyarilar.append("Dosyada <part> yok; ölçüler doğrudan okundu.")

    secili = _part_sec(partlar)
    if len(partlar) > 1:
        uyarilar.append("Dosyada %d part var; en çok notalı olan (%d.) "
                        "ölçüldü." % (len(partlar), secili + 1))

    satirlar_, sureler = [], []
    im, bolum = "—", 1.0
    for olcu in [e for e in partlar[secili] if _yerel(e.tag) == "measure"]:
        bolum = _bolum(olcu, bolum)
        im = _zaman_imi(olcu, im)
        uzunluk, nota, s = _olcu_olc(olcu, bolum)
        sureler.extend(s)
        satirlar_.append({"Ölçü": olcu.get("number", ""), "Zaman": im,
                          "Uzunluk (vuruş)": round(uzunluk, 3),
                          "Nota": nota,
                          "En uzun nota (vuruş)":
                              round(max(s), 3) if s else 0.0})

    tablo = pd.DataFrame(satirlar_)
    if tablo.empty:
        uyarilar.append("Dosyada ölçü bulunamadı.")
    return {"tablo": tablo, "sureler": sureler, "uyarilar": uyarilar}


def ozetle(cozum: dict) -> dict:
    """Ölçü tablosundan usul göstergelerini çıkarır."""
    tablo = cozum.get("tablo")
    sureler = cozum.get("sureler") or []
    if tablo is None or tablo.empty:
        return {"olcu": 0, "imler": {}, "baskin": "—", "cv": 0.0,
                "mod": 0.0, "sapma": 0, "medyan_nota": 0.0,
                "uzun_payi": 0.0, "sapma_payi": 0.0,
                "uyarilar": list(cozum.get("uyarilar", [])) + ["Ölçü yok."]}

    uzunluk = [float(x) for x in tablo["Uzunluk (vuruş)"] if x > 0]
    imler = {k: int(v) for k, v in
             Counter(tablo["Zaman"]).most_common() if k != "—"}
    baskin = next(iter(imler), "—")

    ort = statistics.fmean(uzunluk) if uzunluk else 0.0
    ss = statistics.pstdev(uzunluk) if len(uzunluk) > 1 else 0.0
    cv = ss / ort if ort else 0.0

    mod_say = Counter(round(x, 2) for x in uzunluk).most_common(1)
    mod = mod_say[0][0] if mod_say else 0.0
    sapma = sum(1 for x in uzunluk
                if mod and abs(x - mod) / mod > _ESIK_SAPMA)
    sapma_payi = sapma / len(uzunluk) if uzunluk else 0.0

    medyan = statistics.median(sureler) if sureler else 0.0
    uzun_payi = (sum(1 for s in sureler if s >= _ESIK_UZUN_NOTA) / len(sureler)
                 if sureler else 0.0)

    return {"olcu": len(tablo), "imler": imler, "baskin": baskin, "cv": cv,
            "mod": mod, "sapma": sapma, "sapma_payi": sapma_payi,
            "medyan_nota": medyan, "uzun_payi": uzun_payi,
            "uyarilar": list(cozum.get("uyarilar", []))}


def ayir(oz: dict) -> dict:
    """Kırık / uzun hava kararı; her gerekçe ayrı ayrı döner."""
    uzun, kirik, gerekce = 0, 0, []
    imler = oz["imler"]

    if len(imler) > 1:
        uzun += 2
        gerekce.append("%d farklı zaman imi (%s) — usul değişiyor"
                       % (len(imler), ", ".join(imler)))
    elif len(imler) == 1:
        kirik += 2
        gerekce.append("Tek zaman imi: %s" % oz["baskin"])
    else:
        gerekce.append("Zaman imi yazılmamış")

    if oz["cv"] > _ESIK_CV_UZUN:
        uzun += 2
        gerekce.append("Ölçü uzunluğu değişim katsayısı %.3f — düzensiz"
                       % oz["cv"])
    elif oz["cv"] <= _ESIK_CV:
        kirik += 2
        gerekce.append("Ölçü uzunluğu değişim katsayısı %.3f — düzenli"
                       % oz["cv"])
    else:
        gerekce.append("Ölçü uzunluğu değişim katsayısı %.3f — sınırda"
                       % oz["cv"])

    if oz["sapma_payi"] > _ESIK_SAPMA_PAYI:
        uzun += 2
        gerekce.append("Ölçülerin %%%d'si baskın uzunluktan (%.2f vuruş) "
                       "sapıyor" % (round(100 * oz["sapma_payi"]), oz["mod"]))
    elif oz["sapma_payi"] <= 0.10:
        kirik += 2
        gerekce.append("Ölçüler baskın uzunluğa (%.2f vuruş) yakın"
                       % oz["mod"])

    if oz["medyan_nota"] >= _ESIK_UZUN_NOTA:
        uzun += 1
        gerekce.append("Medyan nota süresi %.2f vuruş — uzun tutulan notalar"
                       % oz["medyan_nota"])
    if oz["uzun_payi"] >= _ESIK_UZUN_PAYI:
        uzun += 1
        gerekce.append("Notaların %%%d'i iki vuruş ve üzeri"
                       % round(100 * oz["uzun_payi"]))
    if oz["baskin"] in USULLER and len(imler) == 1:
        kirik += 1
        gerekce.append("Baskın imi bilinen bir usule karşılık geliyor: %s"
                       % USULLER[oz["baskin"]]["ad"])

    if kirik > uzun and kirik >= 5:
        tur = "Kırık hava"
        guven = "yüksek" if kirik - uzun >= 5 else "orta"
    elif uzun > kirik and uzun >= 4:
        tur = "Uzun hava"
        guven = "yüksek" if uzun - kirik >= 4 else "orta"
    else:
        tur, guven = "Belirsiz", "düşük"

    return {"tur": tur, "guven": guven, "kirik_puan": kirik,
            "uzun_puan": uzun, "gerekce": gerekce}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        raise SystemExit("Kullanım: python usul.py dosya.musicxml")
    c = coz(sys.argv[1])
    o = ozetle(c)
    k = ayir(o)
    print("%d ölçü · baskın %s · cv %.3f" % (o["olcu"], o["baskin"], o["cv"]))
    print("karar:", k["tur"], "(%s)" % k["guven"])
    for g in k["gerekce"]:
        print(" -", g)