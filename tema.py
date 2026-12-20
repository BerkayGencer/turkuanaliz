# -*- coding: utf-8 -*-
"""Tema sözlüğü ve söz düzeyi kodlama.

Tema kategorileri TRT THM repertuvarı üzerinde yapılan konu sınıflandırmalarına
dayanır (aşk/sevda, ayrılık, gurbet, ölüm/ağıt, askerlik, doğa, düğün, mizah).
Temalar kesişimlidir: bir kelime birden fazla temaya yazılabilir.
"""

from __future__ import annotations
import re
import unicodedata

TEMALAR: dict[str, dict] = {
    "sevgi": {
        "ad": "Sevgi / sevgili / güzellik",
        "kelimeler": ["sevda", "sevdiğim", "sevgili", "sevdalı", "yar", "yarim", "yaren",
                      "canan", "can", "gönül", "gül", "bülbül", "zülüf", "zilif", "saç",
                      "kaş", "göz", "sürmeli", "nazlı", "naz", "dilber", "hub", "cemal",
                      "ahu", "elma", "nar", "haleylim", "yandım", "yanıyom", "meyil",
                      "divane", "mecnun", "serhoş", "yarin", "dilber", "güzel", "boy"],
        "kaynak": "Konu sınıflandırması — aşk/sevda kategorisi",
    },
    "ayrilik": {
        "ad": "Ayrılık / hasret / gurbet",
        "kelimeler": ["ayrılık", "ayrılan", "ayrıldım", "firak", "hasret", "hasiret",
                      "özlem", "gurbet", "gurbete", "elden", "el", "eller", "ağla", "ağlar",
                      "ağladır", "yaş", "kan", "dert", "dertli", "efkar", "gam", "keder",
                      "sabır", "dayanamıyom", "uyanamıyom", "gidiyom", "giden", "küs",
                      "sıla", "mihnet", "intizar"],
        "kaynak": "Konu sınıflandırması — ayrılık/gurbet kategorisi",
    },
    "olum": {
        "ad": "Ölüm / ecel / ağıt",
        "kelimeler": ["ölüm", "ölüyom", "ölürsem", "ecel", "mezar", "mezarımı", "kabir",
                      "toprak", "cenaze", "derman", "dermansız", "lokman", "yara", "ağu",
                      "zehir", "hazan", "vade", "vadem", "gafİl", "gafil", "helvacı"],
        "kaynak": "Konu sınıflandırması — ölüm/ağıt kategorisi",
    },
    "goc_yol": {
        "ad": "Göç / yol / haberleşme",
        "kelimeler": ["göç", "göçü", "durna", "turna", "durnam", "name", "mektup",
                      "ilin", "obayı", "oba", "yolcu", "gurbete", "sılaya", "katar",
                      "menzil", "yolunuz", "kervan", "gönder"],
        "kaynak": "Konu sınıflandırması — göç/haberleşme kategorisi",
    },
    "doga": {
        "ad": "Doğa / mevsim / yayla",
        "kelimeler": ["dağ", "dağlar", "yayla", "yaylanın", "yaylaları", "pınar", "punar",
                      "çayır", "çimen", "bağ", "bağları", "bahçe", "bahçanın", "üzüm",
                      "selvi", "servi", "kavak", "çınar", "söğüt", "lale", "lalelerden",
                      "mercan", "koyun", "kuzu", "oğlak", "ay", "gün", "yel", "yağmur",
                      "kar", "menevşe", "karanfil", "sümbül", "kekik", "nane"],
        "kaynak": "Konu sınıflandırması — doğa/çevre kategorisi",
    },
    "dugun_gelin": {
        "ad": "Düğün / gelin / kına",
        "kelimeler": ["gelin", "geline", "kına", "kınalar", "düğün", "nikah", "duvak",
                      "bindallı", "ilvanlı", "güveyi", "oğlan", "kaynana", "gaynanam",
                      "görüm", "görümüm", "yenge", "gaynata", "kız", "ana", "anası",
                      "evlen", "gelinlik", "halay", "haley"],
        "kaynak": "Konu sınıflandırması — kına/düğün kategorisi",
    },
    "tasavvuf": {
        "ad": "Tasavvuf / erkân / nefes",
        "kelimeler": ["pir", "semah", "hak", "hakk", "melek", "cennet", "firdevs", "imam",
                      "şah", "erenler", "kırklar", "cem", "ikrar", "abdal", "nefes",
                      "divan", "divanına", "dolu", "şarap", "mest", "zahid", "kamil",
                      "kâmil", "arif", "sır", "meydan", "secde", "muhammet", "mustafa",
                      "ali", "hasan", "hüseyin", "zeynel", "mahdi", "hoca", "mürai"],
        "kaynak": "Konu sınıflandırması — tasavvuf/tekke kategorisi",
    },
    "askerlik_vatan": {
        "ad": "Askerlik / silah / kahramanlık",
        "kelimeler": ["asker", "tüfek", "martin", "gubur", "kılıç", "cida", "at", "atın",
                      "padişah", "kolordu", "alay", "millet", "ordu", "mehmetçik", "er",
                      "vurdular", "vuruldum", "savaş", "düşman", "bayrak", "yiğit", "mert",
                      "kahraman", "köroğlu", "ayvaz", "kenan", "ceng"],
        "kaynak": "Konu sınıflandırması — asker/kahramanlık kategorisi",
    },
    "mizah_yergi": {
        "ad": "Mizah / yergi / toplumsal eleştiri",
        "kelimeler": ["kedi", "ciğeri", "dallike", "beyhude", "cahil", "nadan", "mürai",
                      "hilebaz", "zalim", "felek", "gahbe", "kahpe", "gammaz", "muhbir",
                      "darıl", "küs", "görümce", "nasihat", "fent", "hile"],
        "kaynak": "Konu sınıflandırması — mizahi türküler kategorisi",
    },
    "is_gunluk": {
        "ad": "İş / gündelik hayat / köy",
        "kelimeler": ["bulguru", "değirmen", "ekeller", "biçeller", "sokuya", "halı",
                      "kilim", "dokuya", "terzi", "liba", "sürü", "çoban", "güderken",
                      "harman", "yorgan", "küp", "kuzu", "sağar", "inek", "ömür"],
        "kaynak": "Konu sınıflandırması — iş türküleri kategorisi",
    },
}

_TR = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")


def normal(s: str) -> str:
    s = str(s).translate(_TR).lower()
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"[^a-zçğıöşü ]", " ", s).strip()


def satirlar(sozler: str) -> list[str]:
    return [l.strip() for l in str(sozler).splitlines() if l.strip()]


def kok_eslesme(token: str, kelime: str) -> bool:
    """Türkçe ek alan biçimler için gövde karşılaştırması."""
    t, k = normal(token), normal(kelime)
    if not t or not k:
        return False
    if t == k:
        return True
    kok = k[:max(4, len(k) - 2)]
    return t.startswith(kok) or (k.startswith(t) and len(t) >= 4)


def tema_bul(token: str) -> list[str]:
    n = normal(token)
    return [tk for tk, v in TEMALAR.items()
            if any(kok_eslesme(n, k) for k in v["kelimeler"])]


def soz_temalari(sozler: str) -> dict:
    """Her tema için eşleşen kelimeler, dizeler ve vuruş frekansı."""
    out = {tk: {"tema": v["ad"], "kelimeler": {}, "dizeler": []} for tk, v in TEMALAR.items()}
    for line in satirlar(sozler):
        for w in normal(line).split():
            for tk in tema_bul(w):
                out[tk]["kelimeler"][w] = out[tk]["kelimeler"].get(w, 0) + 1
                if line not in out[tk]["dizeler"]:
                    out[tk]["dizeler"].append(line)
    return {k: v for k, v in out.items() if v["kelimeler"]}


def tema_etiketi(tk: str) -> str:
    return TEMALAR[tk]["ad"] if tk in TEMALAR else tk