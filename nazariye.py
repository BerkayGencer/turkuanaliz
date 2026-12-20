# -*- coding: utf-8 -*-
"""nazariye.py — perde ızgarası, makam dizileri, çeşni kütüphanesi.

Bloklar:
  1. PERDELER : Arel–Ezgi–Uzdilek (AEU) perde ızgarası, Dügâh = 0 koma.
  2. MAKAMLAR : korpustaki 13 makamın pesten tize dizisi.
  3. CESNILER : dörtlü / beşli kütüphanesi. Her çeşni 27 perdenin her biri
                üzerine aktarılabilir; aktarım en yakın perdeye oturtulur ve
                sapma koma cinsinden raporlanır.

DOGRULANDI = False iken app.py uyarı basar: koma değerleri AEU geleneğine
göre doldurulmuş BAŞLANGIÇ değerleridir. `python nazariye.py` tüm dizileri
ve çeşnileri aralıklarıyla basar; kaynak karşılaştırması o ekranda yapılır.

app.py bu modülden şunları bekler:
    MAKAMLAR, CESNILER, DOGRULANDI, OKTAV, dizi(), perde_adlari(),
    perde_tablosu(), koma(), koma_farki(), cesni_uygula(), cesni_esles()
"""

from __future__ import annotations

DOGRULANDI = False
OKTAV = 53  # Holdrian koması: oktav = 53 eşit parça

# ------------------------------------------------------------ 1. perde ızgarası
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

_BATI = ["La", "La♯", "Si", "Do", "Do♯", "Re", "Re♯", "Mi",
         "Fa", "Fa♯", "Sol", "Sol♯"]

# ------------------------------------------------------------ 2. makam dizileri
MAKAMLAR: dict[str, dict] = {
    "Rast": {
        "dizi": ["Rast", "Dügâh", "Buselik", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye"],
        "karar": "Rast", "dogrulandi": True},
    "Çargâh": {
        "dizi": ["Çargâh", "Neva", "Hüseyni", "Acem", "Gerdaniye",
                 "Muhayyer", "Tiz Buselik", "Tiz Çargâh"],
        "karar": "Çargâh", "dogrulandi": True},
    "Uşşak": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": True},
    "Hicaz": {
        "dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": True},
    "Hüseyni": {
        "dizi": ["Hüseyni", "Acem", "Gerdaniye", "Muhayyer",
                 "Tiz Buselik", "Tiz Çargâh", "Tiz Neva", "Tiz Hüseyni"],
        "karar": "Hüseyni", "dogrulandi": True},
    "Karcığar": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hisar", "Eviç", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": True},
    "Nikriz": {
        "dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                 "Neva", "Hüseyni", "Acem", "Gerdaniye"],
        "karar": "Rast", "dogrulandi": True},
    "Kürdi": {
        "dizi": ["Dügâh", "Kürdi", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": False},
    "Mahur": {
        "dizi": ["Gerdaniye", "Muhayyer", "Tiz Buselik", "Tiz Çargâh",
                 "Tiz Neva", "Tiz Hüseyni", "Tiz Acem", "Tiz Gerdaniye"],
        "karar": "Gerdaniye", "dogrulandi": True},
    "Gülizar": {
        "dizi": ["Dügâh", "Segâh", "Dik Kürdi", "Neva", "Hüseyni",
                 "Acem", "Eviç", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": False},
    "Muhalif": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Gerdaniye", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": False},
    "Bayati Şiraz": {
        "dizi": ["Dügâh", "Segâh", "Çargâh", "Neva",
                 "Hüseyni", "Acem", "Şehnaz", "Muhayyer"],
        "karar": "Dügâh", "dogrulandi": False},
    "Basit Suzinak": {
        "dizi": ["Rast", "Zirgüle", "Buselik", "Çargâh",
                 "Neva", "Hüseyni", "Eviç", "Gerdaniye"],
        "karar": "Rast", "dogrulandi": False},
}

# -------------------------------------------------------- 3. çeşni kütüphanesi
# aralik: ardışık perdeler arası koma değerleri. dörtlü toplamı 22, beşli 31.
CESNILER: list[dict] = [
    {"ad": "Çargâh dörtlüsü",  "tip": "dörtlü", "aralik": [9, 9, 4],     "ornek_kok": "Çargâh"},
    {"ad": "Çargâh beşlisi",   "tip": "beşli",  "aralik": [9, 9, 4, 9],  "ornek_kok": "Çargâh"},
    {"ad": "Rast dörtlüsü",    "tip": "dörtlü", "aralik": [9, 8, 5],     "ornek_kok": "Rast"},
    {"ad": "Rast beşlisi",     "tip": "beşli",  "aralik": [9, 8, 5, 9],  "ornek_kok": "Rast"},
    {"ad": "Uşşak dörtlüsü",   "tip": "dörtlü", "aralik": [5, 8, 9],     "ornek_kok": "Dügâh"},
    {"ad": "Uşşak beşlisi",    "tip": "beşli",  "aralik": [5, 8, 9, 9],  "ornek_kok": "Dügâh"},
    {"ad": "Hicaz dörtlüsü",   "tip": "dörtlü", "aralik": [5, 12, 5],    "ornek_kok": "Dügâh"},
    {"ad": "Hicaz beşlisi",    "tip": "beşli",  "aralik": [5, 12, 5, 9], "ornek_kok": "Dügâh"},
    {"ad": "Hümayun dörtlüsü", "tip": "dörtlü", "aralik": [5, 12, 5],    "ornek_kok": "Dügâh"},
    {"ad": "Hümayun beşlisi",  "tip": "beşli",  "aralik": [5, 12, 5, 9], "ornek_kok": "Dügâh"},
    {"ad": "Nikriz beşlisi",   "tip": "beşli",  "aralik": [5, 12, 5, 9], "ornek_kok": "Rast"},
    {"ad": "Buselik dörtlüsü", "tip": "dörtlü", "aralik": [8, 5, 9],     "ornek_kok": "Buselik"},
    {"ad": "Buselik beşlisi",  "tip": "beşli",  "aralik": [8, 5, 9, 9],  "ornek_kok": "Buselik"},
    {"ad": "Kürdi dörtlüsü",   "tip": "dörtlü", "aralik": [4, 9, 9],     "ornek_kok": "Dügâh"},
    {"ad": "Hüseyni dörtlüsü", "tip": "dörtlü", "aralik": [4, 9, 9],     "ornek_kok": "Hüseyni"},
    {"ad": "Hüseyni beşlisi",  "tip": "beşli",  "aralik": [4, 9, 9, 8],  "ornek_kok": "Hüseyni"},
    {"ad": "Segâh dörtlüsü",   "tip": "dörtlü", "aralik": [5, 8, 9],     "ornek_kok": "Segâh"},
    {"ad": "Saba dörtlüsü",    "tip": "dörtlü", "aralik": [8, 5, 9],     "ornek_kok": "Dügâh"},
]

# --------------------------------------------------------------- normalizasyon
_TR = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def _sade(s: str) -> str:
    s = str(s).strip()
    if "(" in s:
        s = s.split("(")[0]
    s = s.replace("İ", "i").replace("I", "ı").lower().translate(_TR)
    return " ".join(s.split())


_ESANLAM = {
    "rast": "Rast", "cargah": "Çargâh", "ussak": "Uşşak", "hicaz": "Hicaz",
    "huseyni": "Hüseyni", "karcigar": "Karcığar", "nikriz": "Nikriz",
    "kurdi": "Kürdi", "mahur": "Mahur", "gulizar": "Gülizar",
    "muhalif": "Muhalif", "bayati siraz": "Bayati Şiraz",
    "bayati": "Bayati Şiraz", "basit suzinak": "Basit Suzinak",
    "suzinak": "Basit Suzinak",
}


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
    ad = _ESANLAM.get(_sade(makam))
    if ad is None:
        raise KeyError(f"'{makam}' tanımlı değil. Bilinen: {', '.join(MAKAMLAR)}")
    return list(MAKAMLAR[ad]["dizi"])


def karar(makam: str) -> str:
    return dizi(makam)[0]


def dizi_araliklari(makam: str) -> list[int]:
    d = dizi(makam)
    return [koma(b) - koma(a) for a, b in zip(d, d[1:])]


def dogrulanmamis() -> list[str]:
    return [ad for ad, v in MAKAMLAR.items() if not v["dogrulandi"]]


def perde_tablosu() -> list[dict]:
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


# ------------------------------------------------------------------- aktarım
def _en_yakin(x: float) -> tuple[str, int, float]:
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


def _cesni_al(cesni) -> dict:
    if isinstance(cesni, dict):
        return cesni
    ad = _sade(cesni)
    for c in CESNILER:
        if _sade(c["ad"]) == ad:
            return c
    raise KeyError(f"'{cesni}' çeşnisi kütüphanede yok.")


def cesni_uygula(cesni, kok: str) -> list[str]:
    c = _cesni_al(cesni)
    x = koma(kok)
    sonuc = [_en_yakin(x)[0]]
    for a in c["aralik"]:
        x += a
        sonuc.append(_en_yakin(x)[0])
    return sonuc


def cesni_sapma(cesni, kok: str) -> float:
    c = _cesni_al(cesni)
    x = koma(kok)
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
    print("  artan sırada mı:", ks == sorted(ks))

    print("\n=== MAKAM DİZİLERİ ===")
    for ad, v in MAKAMLAR.items():
        d = v["dizi"]
        ar = [koma(b) - koma(a) for a, b in zip(d, d[1:])]
        toplam = koma(d[-1]) - koma(d[0])
        imza = "ok" if toplam == OKTAV else "KONTROL ET"
        bayrak = "" if v["dogrulandi"] else "  [doğrulanmadı]"
        print(f"  {ad:<15}{' – '.join(d)}")
        print(f"  {'':<15}aralık: {'-'.join(map(str, ar))}   "
              f"toplam {toplam} koma ({imza}){bayrak}")

    print("\n=== ÇEŞNİ KÜTÜPHANESİ ===")
    for c in CESNILER:
        t = sum(c["aralik"])
        beklenen = 22 if c["tip"] == "dörtlü" else 31
        imza = "ok" if t == beklenen else f"KONTROL ET (beklenen {beklenen})"
        print(f"  {c['ad']:<20}{c['tip']:<7}{'-'.join(map(str, c['aralik'])):<12}"
              f"toplam {t} ({imza})")
        print(f"  {'':<20}{c['ornek_kok']}: "
              f"{' – '.join(cesni_uygula(c, c['ornek_kok']))}")

    print("\nDOGRULANDI =", DOGRULANDI)
    print("Doğrulanmamış makamlar:", ", ".join(dogrulanmamis()) or "—")


if __name__ == "__main__":
    dogrula()