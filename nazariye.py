# -*- coding: utf-8 -*-
"""nazariye.py — perde ızgarası, makam dizileri, çeşni kütüphanesi.

Üç blok:
  1. PERDELER : Arel–Ezgi–Uzdilek ızgarası, Dügâh = 0 koma, oktav = 53 koma.
  2. MAKAMLAR : korpustaki 13 makamın pesten tize dizisi.
  3. CESNILER : dörtlü/beşli kütüphanesi; her çeşni ızgaradaki perdelerle
                tanımlı, aralıkları modül açılırken hesaplanır.

DOGRULANDI = False iken arayüz uyarı basar: koma değerleri gelenekteki
yerleşik karşılıklardır, tez kaynağınla satır satır karşılaştırılmalıdır.
`python nazariye.py` tüm tabloyu aralıklarıyla basar.

app.py'nin beklediği adlar: MAKAMLAR, CESNILER, DOGRULANDI, OKTAV, dizi(),
perde_adlari(), perde_tablosu(), koma(), koma_farki(), cesni_uygula(),
cesni_esles().
"""

from __future__ import annotations

DOGRULANDI = False
OKTAV = 53

# ------------------------------------------------------------ 1. perde ızgarası
# (perde adı, Dügâh'a göre koma) — değerler artan sırada olmalı.
PERDELER: list[tuple[str, int]] = [
    ("Yegâh", -31),
    ("Hüseyni Aşiran", -22),
    ("Aşiran", -18),
    ("Irak", -13),
    ("Rast", -9),
    ("Zirgüle", -4),
    ("Dügâh", 0),
    ("Kürdi", 4),
    ("Segâh", 5),
    ("Buselik", 8),
    ("Çargâh", 13),
    ("Dik Kürdi", 17),
    ("Neva", 22),
    ("Hisar", 27),
    ("Hüseyni", 31),
    ("Acem", 35),
    ("Eviç", 39),
    ("Gerdaniye", 44),
    ("Şehnaz", 48),
    ("Muhayyer", 53),
    ("Tiz Segâh", 58),
    ("Tiz Buselik", 61),
    ("Tiz Çargâh", 66),
    ("Tiz Neva", 75),
    ("Tiz Hüseyni", 84),
    ("Tiz Acem", 88),
    ("Tiz Gerdaniye", 97),
]

PERDE_KOMA: dict[str, int] = {ad: k for ad, k in PERDELER}
_KOMA_AD: dict[int, str] = {k: ad for ad, k in PERDELER}
_BATI = ["La", "La♯", "Si", "Do", "Do♯", "Re", "Re♯",
         "Mi", "Fa", "Fa♯", "Sol", "Sol♯"]

# ------------------------------------------------------------ 2. makam dizileri
MAKAMLAR: dict[str, dict] = {
    "Rast": {
        "dizi": ["Rast", "Dügâh", "Buselik", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye"],
        "dogrulandi": True,
        "not": "Üst bölgede Eviç kullanımı seyre göre değişir.",
    },
    "Çargâh": {
        "dizi": ["Çargâh", "Neva", "Hüseyni", "Acem", "Gerdaniye",
                 "Muhayyer", "Tiz Buselik", "Tiz Çargâh"],
        "dogrulandi": True,
        "not": "Muhayyer üstünde Buselik kullanımı icraya göre değişir.",
    },
    "Uşşak": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "dogrulandi": True,
        "not": "İkinci derece Segâh (5 koma).",
    },
    "Hicaz": {
        "dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "dogrulandi": True,
        "not": "Segâh–Dik Kürdi aralığı artık ikili (12 koma).",
    },
    "Hüseyni": {
        "dizi": ["Hüseyni", "Acem", "Gerdaniye", "Muhayyer",
                 "Tiz Buselik", "Tiz Çargâh", "Tiz Neva", "Tiz Hüseyni"],
        "dogrulandi": True,
        "not": "Korpusta en sık makam; Hüseyni dörtlüsü 4-9-9.",
    },
    "Karcığar": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hisar", "Eviç", "Gerdaniye", "Muhayyer"],
        "dogrulandi": True,
        "not": "Alt bölgede Uşşak, üst bölgede Hicaz.",
    },
    "Nikriz": {
        "dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                 "Neva", "Hüseyni", "Acem", "Gerdaniye"],
        "dogrulandi": True,
        "not": "Hicaz örüntüsü Rast perdesinde.",
    },
    "Kürdi": {
        "dizi": ["Dügâh", "Kürdi", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "dogrulandi": False,
        "not": "İkinci derece Kürdi (4 koma). Kayıtta 'Si alterasyonlu' geçen "
               "türküde Segâh (5 koma) alternatifi denenmeli.",
    },
    "Mahur": {
        "dizi": ["Gerdaniye", "Muhayyer", "Tiz Buselik", "Tiz Çargâh",
                 "Tiz Neva", "Tiz Hüseyni", "Tiz Acem", "Tiz Gerdaniye"],
        "dogrulandi": True,
        "not": "Rast örüntüsünün Gerdaniye perdesindeki şeddi.",
    },
    "Gülizar": {
        "dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva", "Hüseyni",
                 "Acem", "Eviç", "Gerdaniye", "Muhayyer"],
        "dogrulandi": False,
        "not": "Başlangıç dizisi; kaynaktaki tarifle düzeltilmeli.",
    },
    "Muhalif": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "dogrulandi": False,
        "not": "Korpusta tek türküde geçiyor; kaynaktan doğrulanmalı.",
    },
    "Bayati Şiraz": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Şehnaz", "Muhayyer"],
        "dogrulandi": False,
        "not": "Üst bölgede Şehnaz perdesi.",
    },
    "Basit Suzinak": {
        "dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                 "Neva", "Hüseyni", "Eviç", "Gerdaniye"],
        "dogrulandi": False,
        "not": "Başlangıç dizisi; kaynaktan doğrulanmalı.",
    },
}

# ------------------------------------------------------- 3. çeşni kütüphanesi
# Her çeşni ızgaradaki perdelerle tanımlı; aralıklar aşağıda hesaplanır.
CESNILER: list[dict] = [
    {"ad": "Çargâh dörtlüsü",  "tip": "dörtlü", "ornek_kok": "Çargâh",
     "perdeler": ["Çargâh", "Neva", "Hüseyni", "Acem"]},
    {"ad": "Çargâh beşlisi",   "tip": "beşli",  "ornek_kok": "Çargâh",
     "perdeler": ["Çargâh", "Neva", "Hüseyni", "Acem", "Gerdaniye"]},
    {"ad": "Rast dörtlüsü",    "tip": "dörtlü", "ornek_kok": "Rast",
     "perdeler": ["Rast", "Dügâh", "Buselik", "Çargâh"]},
    {"ad": "Rast beşlisi",     "tip": "beşli",  "ornek_kok": "Rast",
     "perdeler": ["Rast", "Dügâh", "Buselik", "Çargâh", "Neva"]},
    {"ad": "Uşşak dörtlüsü",   "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Çargâh", "Neva"]},
    {"ad": "Uşşak beşlisi",    "tip": "beşli",  "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Çargâh", "Neva", "Hüseyni"]},
    {"ad": "Hicaz dörtlüsü",   "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Dik Kürdi", "Neva"]},
    {"ad": "Hicaz beşlisi",    "tip": "beşli",  "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Segâh", "Dik Kürdi", "Neva", "Hüseyni"]},
    {"ad": "Nikriz beşlisi",   "tip": "beşli",  "ornek_kok": "Rast",
     "perdeler": ["Rast", "Zirgüle", "Buselik", "Çargâh", "Neva"]},
    {"ad": "Kürdi dörtlüsü",   "tip": "dörtlü", "ornek_kok": "Dügâh",
     "perdeler": ["Dügâh", "Kürdi", "Çargâh", "Neva"]},
    {"ad": "Hüseyni dörtlüsü", "tip": "dörtlü", "ornek_kok": "Hüseyni",
     "perdeler": ["Hüseyni", "Acem", "Gerdaniye", "Muhayyer"]},
]

# --------------------------------------------------------------- normalizasyon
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


# ------------------------------------------------------------------- erişimci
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
    """Arayüz için perde tablosu; Batı karşılığı eşit tampereman varsayımıyla."""
    rows = []
    for ad, k in PERDELER:
        yarim = k / (OKTAV / 12)
        rows.append({
            "Perde": ad,
            "Koma": k,
            "Yaklaşık Batı": _BATI[int(round(yarim)) % 12],
            "ET sapması (koma)": round(k - round(yarim) * OKTAV / 12, 2),
        })
    return rows


# -------------------------------------------------------------------- aktarım
def _en_yakin(x: float) -> tuple[str, float, float]:
    """x koma konumuna en yakın perde: (ad, koma, sapma)."""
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


def _aralik(perdeler: list[str]) -> list[int]:
    return [koma(b) - koma(a) for a, b in zip(perdeler, perdeler[1:])]


for _c in CESNILER:                      # aralıklar ızgaradan hesaplanır
    _c["aralik"] = _aralik(_c["perdeler"])


def _cesni_al(cesni) -> dict:
    if isinstance(cesni, dict):
        return cesni
    hedef = _sade(cesni)
    for c in CESNILER:
        if _sade(c["ad"]) == hedef:
            return c
    raise KeyError(f"'{cesni}' çeşnisi kütüphanede yok.")


def cesni_uygula(cesni, kok: str) -> list[str]:
    """Çeşniyi verilen kök perde üzerine aktarır; her adım en yakın perdeye oturur."""
    c = _cesni_al(cesni)
    x = float(koma(kok))
    sonuc = [_en_yakin(x)[0]]
    for a in c["aralik"]:
        x += a
        sonuc.append(_en_yakin(x)[0])
    return sonuc


def cesni_sapma(cesni, kok: str) -> float:
    """Aktarımın ızgaraya otururken yaptığı toplam sapma (koma)."""
    c = _cesni_al(cesni)
    x = float(koma(kok))
    toplam = abs(_en_yakin(x)[2])
    for a in c["aralik"]:
        x += a
        toplam += abs(_en_yakin(x)[2])
    return round(toplam, 2)


def cesni_esles(perdeler, en_iyi: int = 12) -> list[dict]:
    """Gözlenen perde kümesini kütüphanedeki tüm aktarımlarla karşılaştırır.

    skor   : çeşninin perdelerinden kaçta kaçı gözlemde var (0-1)
    kapsam : gözlenen perdelerin kaçta kaçı çeşniyle açıklanıyor (0-1)
    """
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
            sonuc.append({
                "ad": c["ad"],
                "tip": c["tip"],
                "kok": kok,
                "skor": round(len(ortak) / len(kume), 3),
                "kapsam": round(len(ortak) / len(gozlem), 3),
                "perdeler": " – ".join(d),
            })
    sonuc.sort(key=lambda r: (-r["skor"], -r["kapsam"]))
    return sonuc[:en_iyi]


# -------------------------------------------------------------------- denetim
def dogrula() -> None:
    print("=== PERDE IZGARASI (Dügâh = 0 koma) ===")
    for r in perde_tablosu():
        print(f"  {r['Perde']:<18}{r['Koma']:>5} koma   "
              f"{r['Yaklaşık Batı']:<6} (ET sapma {r['ET sapması (koma)']:+.2f})")
    ks = [k for _, k in PERDELER]
    print("  sıra artan mı:", ks == sorted(ks))

    print("\n=== MAKAM DİZİLERİ ===")
    for ad, v in MAKAMLAR.items():
        d = v["dizi"]
        ar = [koma(b) - koma(a) for a, b in zip(d, d[1:])]
        toplam = koma(d[-1]) - koma(d[0])
        imza = "ok" if toplam == OKTAV else "KONTROL ET"
        bayrak = "" if v["dogrulandi"] else "  [doğrulanmadı]"
        print(f"  {ad:<15} {' – '.join(d)}")
        print(f"  {'':<15} aralık: {'-'.join(map(str, ar))}  "
              f"toplam {toplam} koma ({imza}){bayrak}")

    print("\n=== ÇEŞNİ KÜTÜPHANESİ ===")
    for c in CESNILER:
        t = sum(c["aralik"])
        beklenen = 22 if c["tip"] == "dörtlü" else 31
        imza = "ok" if t == beklenen else f"KONTROL ET (beklenen {beklenen})"
        print(f"  {c['ad']:<20}{c['tip']:<7}"
              f"{'-'.join(map(str, c['aralik'])):<14}toplam {t} ({imza})")
        print(f"  {'':<20}{c['ornek_kok']}: {' – '.join(c['perdeler'])}")

    print("\nDOGRULANDI =", DOGRULANDI)
    print("Doğrulanmamış makamlar:", ", ".join(dogrulanmamis_makamlar()) or "—")


if __name__ == "__main__":
    dogrula()