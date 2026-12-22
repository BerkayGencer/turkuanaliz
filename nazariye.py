# -*- coding: utf-8 -*-
"""nazariye.py — perde ızgarası, makam dizileri, çeşni kütüphanesi.

Dügâh = 0 koma, oktav = 53 koma. Her çeşni ızgaradaki perdelerle tanımlı,
aralıkları modül açılırken hesaplanır. DOGRULANDI = False iken arayüz uyarı
basar: koma değerleri gelenekteki yerleşik karşılıklardır, kaynakla
karşılaştırılmalıdır.
"""

from __future__ import annotations

DOGRULANDI = False
OKTAV = 53

PERDELER: list[tuple[str, int]] = [
    ("Yegâh", -31), ("Hüseyni Aşiran", -22), ("Aşiran", -18), ("Irak", -13),
    ("Rast", -9), ("Zirgüle", -4), ("Dügâh", 0), ("Kürdi", 4), ("Segâh", 5),
    ("Buselik", 8), ("Çargâh", 13), ("Dik Kürdi", 17), ("Neva", 22),
    ("Hisar", 27), ("Hüseyni", 31), ("Acem", 35), ("Eviç", 39),
    ("Gerdaniye", 44), ("Şehnaz", 48), ("Muhayyer", 53), ("Tiz Segâh", 58),
    ("Tiz Buselik", 61), ("Tiz Çargâh", 66), ("Tiz Neva", 75),
    ("Tiz Hüseyni", 84), ("Tiz Acem", 88), ("Tiz Gerdaniye", 97),
]

PERDE_KOMA: dict[str, int] = {ad: k for ad, k in PERDELER}
_KOMA_AD: dict[int, str] = {k: ad for ad, k in PERDELER}
_BATI = ["La", "La♯", "Si", "Do", "Do♯", "Re", "Re♯",
         "Mi", "Fa", "Fa♯", "Sol", "Sol♯"]

MAKAMLAR: dict[str, dict] = {
    "Rast": {"dizi": ["Rast", "Dügâh", "Buselik", "Çargâh", "Neva",
                      "Hüseyni", "Acem", "Gerdaniye"], "dogrulandi": True},
    "Çargâh": {"dizi": ["Çargâh", "Neva", "Hüseyni", "Acem", "Gerdaniye",
                        "Muhayyer", "Tiz Buselik", "Tiz Çargâh"],
               "dogrulandi": True},
    "Uşşak": {"dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                       "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
              "dogrulandi": True},
    "Hicaz": {"dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva",
                       "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
              "dogrulandi": True},
    # Hüseyni'de durak Dügâh, güçlü Hüseyni'dir; donanımda Si için koma
    # bemolü (Segâh) bulunur. Porte yazımında bu perde "Si bemol" yazılır.
    # Dizi bu yüzden Dügâh'tan başlar. Uşşak ile perde kümesi aynıdır;
    # ayrım güçlü perde ve seyirdedir.
    "Hüseyni": {"dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                         "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
                "dogrulandi": True},
    "Karcığar": {"dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                          "Hisar", "Eviç", "Gerdaniye", "Muhayyer"],
                 "dogrulandi": True},
    "Nikriz": {"dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                        "Neva", "Hüseyni", "Acem", "Gerdaniye"],
               "dogrulandi": True},
    "Kürdi": {"dizi": ["Dügâh", "Kürdi", "Çargâh", "Neva",
                       "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
              "dogrulandi": False},
    "Mahur": {"dizi": ["Gerdaniye", "Muhayyer", "Tiz Buselik", "Tiz Çargâh",
                       "Tiz Neva", "Tiz Hüseyni", "Tiz Acem",
                       "Tiz Gerdaniye"], "dogrulandi": True},
    "Gülizar": {"dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva", "Hüseyni",
                         "Acem", "Eviç", "Gerdaniye", "Muhayyer"],
                "dogrulandi": False},
    "Muhalif": {"dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                         "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
                "dogrulandi": False},
    "Bayati Şiraz": {"dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                              "Hüseyni", "Acem", "Şehnaz", "Muhayyer"],
                     "dogrulandi": False},
    "Basit Suzinak": {"dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                               "Neva", "Hüseyni", "Eviç", "Gerdaniye"],
                      "dogrulandi": False},
}

CESNILER: list[dict] = [
    {"ad": "Çargâh dörtlüsü", "tip": "dörtlü", "ornek_kok": "Çargâh",
     "perdeler": ["Çargâh", "Neva", "Hüseyni", "Acem"]},
    {"ad": "Çargâh beşlisi", "tip": "beşli", "ornek_kok": "Çargâh",
     "perdeler": ["Çargâh", "Neva", "Hüseyni", "Acem", "Gerdaniye"]},
    {"ad": "Rast dörtlüsü", "tip": "dörtlü", "ornek_kok": "Rast",
     "perdeler": ["Rast", "Dügâh", "Buselik", "Çargâh"]},
    {"ad": "Rast beşlisi", "tip": "beşli", "ornek_kok": "Rast",
     "perdeler": ["Rast", "Dügâh", "Buselik", "Çargâh", "Neva"]},
    {"ad": "Uşşak dörtlüsü", "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Çargâh", "Neva"]},
    {"ad": "Uşşak beşlisi", "tip": "beşli", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Çargâh", "Neva", "Hüseyni"]},
    {"ad": "Hicaz dörtlüsü", "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Dik Kürdi", "Neva"]},
    {"ad": "Hicaz beşlisi", "tip": "beşli", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Dik Kürdi", "Neva", "Hüseyni"]},
    {"ad": "Nikriz beşlisi", "tip": "beşli", "ornek_kok": "Rast",
     "perdeler": ["Rast", "Zirgüle", "Buselik", "Çargâh", "Neva"]},
    {"ad": "Kürdi dörtlüsü", "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Kürdi", "Çargâh", "Neva"]},
    {"ad": "Hüseyni dörtlüsü", "tip": "dörtlü", "ornek_kok": "Hüseyni",
     "perdeler": ["Hüseyni", "Acem", "Gerdaniye", "Muhayyer"]},
]

_TR = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_MAKAM_ESANLAM = {
    "rast": "Rast", "cargah": "Çargâh", "ussak": "Uşşak", "hicaz": "Hicaz",
    "huseyni": "Hüseyni", "karcigar": "Karcığar", "nikriz": "Nikriz",
    "kurdi": "Kürdi", "mahur": "Mahur", "gulizar": "Gülizar",
    "muhalif": "Muhalif", "bayati siraz": "Bayati Şiraz",
    "bayati": "Bayati Şiraz", "basit suzinak": "Basit Suzinak",
    "suzinak": "Basit Suzinak",
}


def _sade(s: str) -> str:
    s = str(s).strip()
    if "(" in s:
        s = s.split("(")[0]
    s = s.replace("İ", "i").replace("I", "ı").lower().translate(_TR)
    return " ".join(s.split())


def perde_adlari() -> list[str]:
    return [ad for ad, _ in PERDELER]


def koma(perde: str) -> int:
    if perde in PERDE_KOMA:
        return PERDE_KOMA[perde]
    hedef = _sade(perde)
    for ad, k in PERDELER:
        if _sade(ad) == hedef:
            return k
    raise KeyError(f"'{perde}' perdesi ızgarada yok.")


def koma_farki(a: str, b: str) -> int:
    return koma(b) - koma(a)


def dizi(makam: str) -> list[str]:
    ad = _MAKAM_ESANLAM.get(_sade(makam))
    if ad is None:
        raise KeyError(f"'{makam}' tanımlı değil. Bilinen: {', '.join(MAKAMLAR)}")
    return list(MAKAMLAR[ad]["dizi"])


def dizi_araliklari(makam: str) -> list[int]:
    d = dizi(makam)
    return [koma(b) - koma(a) for a, b in zip(d, d[1:])]


def dogrulanmamis_makamlar() -> list[str]:
    return [ad for ad, v in MAKAMLAR.items() if not v["dogrulandi"]]


def perde_tablosu() -> list[dict]:
    rows = []
    for ad, k in PERDELER:
        yarim = k / (OKTAV / 12)
        rows.append({"Perde": ad, "Koma": k,
                     "Yaklaşık Batı": _BATI[int(round(yarim)) % 12],
                     "ET sapması (koma)": round(k - round(yarim) * OKTAV / 12, 2)})
    return rows


def _en_yakin(x: float) -> tuple[str, float, float]:
    if x in _KOMA_AD:
        return _KOMA_AD[x], x, 0.0
    en_iyi = None
    for ad, k in PERDELER:
        m = round((x - k) / OKTAV)
        kk = k + m * OKTAV
        sapma = x - kk
        if en_iyi is None or abs(sapma) < abs(en_iyi[2]):
            en_iyi = (ad, kk, sapma)
    return en_iyi


for _c in CESNILER:
    _c["aralik"] = [koma(b) - koma(a)
                    for a, b in zip(_c["perdeler"], _c["perdeler"][1:])]


def _cesni_al(cesni) -> dict:
    if isinstance(cesni, dict):
        return cesni
    hedef = _sade(cesni)
    for c in CESNILER:
        if _sade(c["ad"]) == hedef:
            return c
    raise KeyError(f"'{cesni}' çeşnisi kütüphanede yok.")


def cesni_uygula(cesni, kok: str) -> list[str]:
    c = _cesni_al(cesni)
    x = float(koma(kok))
    sonuc = [_en_yakin(x)[0]]
    for a in c["aralik"]:
        x += a
        sonuc.append(_en_yakin(x)[0])
    return sonuc


def cesni_sapma(cesni, kok: str) -> float:
    c = _cesni_al(cesni)
    x = float(koma(kok))
    toplam = abs(_en_yakin(x)[2])
    for a in c["aralik"]:
        x += a
        toplam += abs(_en_yakin(x)[2])
    return round(toplam, 2)


def cesni_esles(perdeler, en_iyi: int = 12) -> list[dict]:
    gozlem = set()
    for p in perdeler:
        try:
            gozlem.add(koma(p) % OKTAV)
        except KeyError:
            continue
    if not gozlem:
        return []
    sonuc = []
    for c in CESNILER:
        for kok in perde_adlari():
            d = cesni_uygula(c, kok)
            kume = {koma(x) % OKTAV for x in d}
            ortak = gozlem & kume
            if not ortak:
                continue
            sonuc.append({"ad": c["ad"], "tip": c["tip"], "kok": kok,
                          "skor": round(len(ortak) / len(kume), 3),
                          "kapsam": round(len(ortak) / len(gozlem), 3),
                          "perdeler": " – ".join(d)})
    sonuc.sort(key=lambda r: (-r["skor"], -r["kapsam"]))
    return sonuc[:en_iyi]


# Porte yazımında kullanılan adlar; Dügâh = La kabulüyle.
YAZIM_ADLARI = ["La", "Si♭", "Si", "Do", "Do♯", "Re",
                "Mi♭", "Mi", "Fa", "Fa♯", "Sol", "Sol♯"]


def yazim_adi(perde: str) -> str:
    """Perdenin porte yazımındaki adı (kuramsal ad değil)."""
    y = koma(perde) / (OKTAV / 12)
    return YAZIM_ADLARI[int(round(y)) % 12]


def dizi_yazim(makam: str) -> list:
    """Dizinin porte yazımındaki adları, pesten tize."""
    return [yazim_adi(p) for p in dizi(makam)]


if __name__ == "__main__":
    print("=== PERDELER ===")
    for r in perde_tablosu():
        print(f"{r['Perde']:<18}{r['Koma']:>5} koma  {r['Yaklaşık Batı']}")
    print("\n=== MAKAM DİZİLERİ ===")
    for ad, v in MAKAMLAR.items():
        d = v["dizi"]
        ar = [koma(b) - koma(a) for a, b in zip(d, d[1:])]
        print(f"{ad:<15} {'-'.join(map(str, ar)):<26} "
              f"toplam {koma(d[-1]) - koma(d[0])}  "
              f"[{' – '.join(dizi_yazim(ad))}]"
              f"{'' if v['dogrulandi'] else '  [doğrulanmadı]'}")
    print("\n=== ÇEŞNİLER ===")
    for c in CESNILER:
        print(f"{c['ad']:<20}{'-'.join(map(str, c['aralik'])):<14} "
              f"toplam {sum(c['aralik'])}")
    print("\nDoğrulanmamış:", ", ".join(dogrulanmamamis_makamlar()))