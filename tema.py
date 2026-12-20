# -*- coding: utf-8 -*-
"""tema.py — tema sözlüğü ve söz düzeyi kodlama.

Tema kategorileri, türkü sözlerine uygulanan kapalı kodlama şemasıdır: her
tema anahtar kelimelerle tanımlanır, kodlama gövde karşılaştırmasıyla
yapılır ve frekans + dize listesi olarak raporlanır. Kategori iskeleti,
yöre türküleri üzerine yapılmış tasnif çalışmalarındaki başlıklarla
(ağıt/ölüm, sevgi, kına/düğün, aşk-ayrılık, askerlik, beddua, gurbet,
iş/imece, mizah) hizalı tutulmuştur.

app.py bu modülden şunları bekler:
    TEMALAR, normal(), satirlar(), tema_bul(), soz_temalari()
"""

from __future__ import annotations

import re
import unicodedata

TEMALAR: dict[str, dict] = {
    "sevgi": {
        "ad": "Sevgi / sevgili / güzellik",
        "kelimeler": [
            "sevda", "sevdiğim", "sevgili", "sevip", "yar", "yarim", "yaren",
            "canan", "can", "gönül", "gül", "bülbül", "zülüf", "zilif",
            "saç", "kaş", "göz", "sürmeli", "nazlı", "naz", "dilber", "hub",
            "cemal", "ahu", "elma", "nar", "sarı", "yandım", "yanıyom",
            "meyil", "divane", "mecnun", "serhoş", "güzel", "boy", "edasını",
        ],
    },
    "ayrilik": {
        "ad": "Ayrılık / hasret / özlem",
        "kelimeler": [
            "ayrılık", "ayrılan", "ayrıldım", "firak", "hasret", "hasiret",
            "özlem", "gurbet", "gurbete", "elden", "el", "eller", "ağla",
            "ağlar", "ağlamak", "yaş", "kan", "dert", "dertli", "efkar",
            "gam", "keder", "sabır", "dayanamıyom", "uyanamıyom", "küs",
            "yolcu", "gidiyom", "giden", "değme", "felek",
        ],
    },
    "olum": {
        "ad": "Ölüm / ecel / derman",
        "kelimeler": [
            "ölüm", "ölüyom", "ölürsem", "ecel", "mezar", "kabir", "toprak",
            "cenaze", "derman", "dermansız", "lokman", "yara", "ağu", "zehir",
            "hazan", "hücre", "ağıt", "öldürür", "vurdular",
        ],
    },
    "goc_yol": {
        "ad": "Göç / yol / haberleşme",
        "kelimeler": [
            "göç", "göçü", "durna", "turna", "name", "mektup", "ilin",
            "obayı", "sılaya", "katar", "gönder", "uğrar", "yolunu",
            "köprü", "geçemiyom",
        ],
    },
    "doga": {
        "ad": "Doğa / mevsim / yayla",
        "kelimeler": [
            "dağ", "yayla", "yaylanın", "yaylaları", "pınar", "pınarın",
            "çayır", "çimen", "bağ", "bahçe", "bahçanın", "üzüm", "nar",
            "selvi", "servi", "kavak", "çınar", "söğüt", "lale", "mercan",
            "koyun", "kuzu", "oğlak", "ay", "gün", "yel", "yağmur", "kar",
            "menevşe", "karanfil", "tarla", "değirmen",
        ],
    },
    "dugun_gelin": {
        "ad": "Düğün / gelin / kına",
        "kelimeler": [
            "gelin", "kına", "düğün", "nikah", "duvak", "bindallı",
            "ilvanlı", "güveyi", "oğlan", "kaynana", "görüm", "yenge",
            "gaynata", "gaynatam", "kız", "ana", "anam", "evlen", "gelinin",
        ],
    },
    "tasavvuf": {
        "ad": "Tasavvuf / erkân / nefes",
        "kelimeler": [
            "pir", "semah", "hak", "hakk", "melek", "cennet", "firdevs",
            "imam", "şah", "erenler", "kırklar", "cem", "ikrar", "abdal",
            "nefes", "divan", "dolu", "şarap", "mest", "zahid", "kamil",
            "arif", "sır", "meydan", "secde", "muhammet", "mustafa", "ali",
            "hasan", "hüseyin", "nur", "kabe", "musa", "isa", "meryem",
        ],
    },
    "askerlik_vatan": {
        "ad": "Askerlik / silah / vatan",
        "kelimeler": [
            "asker", "tüfek", "martin", "gubur", "kılıç", "cida", "at",
            "padişah", "kolordu", "alay", "millet", "ordu", "mehmetçik",
            "er", "vuruldum", "savaş", "düşman", "bayrak", "askerlik",
            "gardaş", "yiğit",
        ],
    },
    "mizah_yergi": {
        "ad": "Mizah / yergi / toplumsal eleştiri",
        "kelimeler": [
            "kedi", "ciğer", "dallike", "beyhude", "cahil", "nadan",
            "mürai", "hilebaz", "zalim", "kahpe", "gammaz", "muhbir",
            "şaklaban", "maskara", "delil",
        ],
    },
}

_TR = str.maketrans({"İ": "i", "I": "ı", "Ş": "ş", "Ğ": "ğ", "Ü": "ü",
                     "Ö": "ö", "Ç": "ç"})


def normal(s: str) -> str:
    s = str(s).translate(_TR).lower()
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"[^a-zçğıöşü ]", " ", s).strip()


def satirlar(sozler: str) -> list[str]:
    return [l.strip() for l in str(sozler).splitlines() if l.strip()]


def kok_eslesme(token: str, kelime: str) -> bool:
    """Türkçe ek alan biçimleri yakalayan gövde karşılaştırması."""
    t, k = normal(token), normal(kelime)
    if not t or not k:
        return False
    if t == k:
        return True
    kok = k[:max(4, len(k) - 2)]
    return t.startswith(kok) or (t.startswith(k) and len(t) >= 4)


def tema_bul(token: str) -> list[str]:
    return [tk for tk, v in TEMALAR.items()
            if any(kok_eslesme(token, k) for k in v["kelimeler"])]


def soz_temalari(sozler: str) -> dict:
    """Her tema için eşleşen kelimeler, frekanslar ve dizeler."""
    out = {tk: {"tema": v["ad"], "kelimeler": {}, "dizeler": []}
           for tk, v in TEMALAR.items()}
    for line in satirlar(sozler):
        for w in normal(line).split():
            for tk in tema_bul(w):
                out[tk]["kelimeler"][w] = out[tk]["kelimeler"].get(w, 0) + 1
                if line not in out[tk]["dizeler"]:
                    out[tk]["dizeler"].append(line)
    return {k: v for k, v in out.items() if v["kelimeler"]}


if __name__ == "__main__":
    for tk, v in TEMALAR.items():
        print(f"{tk:<16}{v['ad']:<45}{len(v['kelimeler'])} anahtar kelime")