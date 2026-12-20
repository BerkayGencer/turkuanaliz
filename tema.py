# -*- coding: utf-8 -*-
"""tema.py — söz düzeyi tema kodlaması (10 tema, gövde karşılaştırmalı).

Yanlış pozitifleri azaltmak için iki ayıklama yapıldı:
  * "el"/"eller" ayrılık listesinden çıkarıldı — metinde el (organ) anlamında
    geçiyor; "elden" ve "gurbet" ayrılık temasını taşımaya devam ediyor.
  * "can"/"canım" sevgi listesinden çıkarıldı — neredeyse her nakaratta
    seslenme ünlemi olarak geçiyor; sevgi teması "canan", "yar", "sevda" ile
    yakalanıyor.
"gül" hem çiçek hem sevgili anlamında kullanıldığı için iki temada bırakıldı;
belirsizlik yöntem bölümünde raporlanmalı.
"""

from __future__ import annotations

import re
import unicodedata

TEMALAR: dict[str, dict] = {
    "sevgi": {
        "ad": "Sevgi / sevgili / güzellik",
        "kelimeler": [
            "sevda", "sevdiğim", "sevgili", "sevdalı", "yar", "yarim", "yaren",
            "canan", "gönül", "gül", "bülbül", "zülüf", "zilif", "saç", "kaş",
            "göz", "sürmeli", "nazlı", "naz", "dilber", "hub", "cemal", "ahu",
            "elma", "nar", "haleylim", "yandım", "yanıyom", "meyil", "divane",
            "mecnun", "serhoş", "güzel", "güzellik", "boy", "sarı", "siyah",
            "örgü", "kekil", "yanağı", "dudak",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "ayrilik": {
        "ad": "Ayrılık / hasret / özlem",
        "kelimeler": [
            "ayrılık", "ayrılan", "ayrıldım", "firak", "hasret", "hasiret",
            "özlem", "gurbet", "gurbete", "elden", "ağla", "ağlar", "yaş",
            "kan", "dert", "dertli", "efkar", "gam", "keder", "sabır",
            "dayanamıyom", "uyanamıyom", "yol", "gidiyom", "giden", "küs",
            "yalunuz", "yalınız", "kimsesiz", "mihnet", "arzu", "ferman",
            "yazgı", "intizar",
        ],
        "dayanak": "Tema kodlaması + dize bazlı duygu çıkarımı",
    },
    "olum": {
        "ad": "Ölüm / ecel / derman",
        "kelimeler": [
            "ölüm", "ölüyom", "ölürsem", "ecel", "mezar", "kabir", "toprak",
            "cenaze", "derman", "dermansız", "lokman", "yara", "ağu", "zehir",
            "hazan", "hücre", "sabah", "yatsı", "imam", "helvacı", "ağıt",
            "ölmek", "ciger", "ciğer",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "goc_yol": {
        "ad": "Göç / yol / haberleşme",
        "kelimeler": [
            "göç", "göçü", "durna", "turna", "name", "mektup", "oba", "yolcu",
            "gelin", "sıla", "katar", "menzil", "haber", "selam", "kervan",
            "bağdat", "yolunuz",
        ],
        "dayanak": "Dize bazlı duygu çıkarımı + duygu sınıflandırma",
    },
    "doga": {
        "ad": "Doğa / mevsim / yayla",
        "kelimeler": [
            "dağ", "yayla", "yaylanın", "pınar", "punar", "çayır", "çimen",
            "bağ", "bahçe", "bahça", "üzüm", "nar", "selvi", "servi", "kavak",
            "gavak", "çınar", "söğüt", "lale", "mercan", "koyun", "kuzu",
            "oğlak", "ay", "gün", "yel", "yağmur", "kar", "menevşe",
            "karanfil", "gül", "bülbül", "değirmen", "harman", "dere", "kaya",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "dugun_gelin": {
        "ad": "Düğün / gelin / kına",
        "kelimeler": [
            "gelin", "kına", "düğün", "nikah", "duvak", "bindallı", "ilvanlı",
            "güveyi", "oğlan", "kaynana", "görüm", "yenge", "gaynata", "kız",
            "evlen", "gerdek", "kutlu", "yüzük", "kavil", "ikrar", "çeyiz",
            "halay", "sema", "meclis",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "askerlik_vatan": {
        "ad": "Askerlik / silah / vatan",
        "kelimeler": [
            "asker", "tüfek", "martin", "gubur", "kılıç", "cida", "padişah",
            "kolordu", "alay", "millet", "ordu", "mehmetçik", "er", "vurdular",
            "vuruldum", "savaş", "düşman", "bayrak", "cenk", "kurşun",
            "carcırum", "tugay", "meydan",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "tasavvuf": {
        "ad": "Tasavvuf / erkân / nefes",
        "kelimeler": [
            "pir", "semah", "hak", "hakk", "melek", "cennet", "firdevs",
            "imam", "şah", "erenler", "kırklar", "cem", "abdal", "nefes",
            "divan", "dolu", "şarap", "mest", "zahid", "kamil", "arif", "sır",
            "meydan", "secde", "muhammet", "mustafa", "ali", "hasan",
            "hüseyin", "bektaş", "balım", "tecelli", "aşina", "küntü",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "is_imece": {
        "ad": "İş / imece / gündelik yaşam",
        "kelimeler": [
            "bulgur", "kaynat", "değirmen", "tarla", "ekin", "orak", "biç",
            "inek", "testi", "küp", "güğüm", "odun", "köz", "mangal", "terzi",
            "liba", "dokuy", "kilim", "halı", "soku", "pazar", "çuval",
            "kağnı", "düven", "sürü", "çoban",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "mizah_yergi": {
        "ad": "Mizah / yergi / toplumsal eleştiri",
        "kelimeler": [
            "kedi", "ciğer", "dallike", "beyhude", "cahil", "nadan", "mürai",
            "hilebaz", "zalim", "felek", "kahpe", "gammaz", "muhbir", "kaynana",
            "görüm", "alay", "maskara", "divane", "hezeran", "gahbe",
        ],
        "dayanak": "Tema kodlaması + duygu sınıflandırma",
    },
}

_TR = str.maketrans({"İ": "i", "I": "ı", "Ş": "ş", "Ğ": "ğ",
                     "Ü": "ü", "Ö": "ö", "Ç": "ç"})
_KELIME = re.compile(r"[a-zçğıöşü]+")


def normal(s: str) -> str:
    s = str(s).translate(_TR).lower()
    s = unicodedata.normalize("NFC", s)
    return " ".join(_KELIME.findall(s))


def satirlar(sozler: str) -> list[str]:
    return [l.strip() for l in str(sozler).splitlines() if l.strip()]


def kok_eslesme(token: str, kelime: str) -> bool:
    t, k = normal(token), normal(kelime)
    if not t or not k:
        return False
    if t == k:
        return True
    if len(k) <= 3 or len(t) <= 2:
        return False
    kok = k[:max(4, len(k) - 2)]
    return t.startswith(kok) or (k.startswith(t) and len(t) >= 4)


def tema_bul(token: str) -> list[str]:
    return [tk for tk, v in TEMALAR.items()
            if any(kok_eslesme(token, k) for k in v["kelimeler"])]


def soz_temalari(sozler: str) -> dict:
    out = {tk: {"tema": v["ad"], "kelimeler": {}, "dizeler": []}
           for tk, v in TEMALAR.items()}
    for line in satirlar(sozler):
        for w in normal(line).split():
            for tk in tema_bul(w):
                out[tk]["kelimeler"][w] = out[tk]["kelimeler"].get(w, 0) + 1
                if line not in out[tk]["dizeler"]:
                    out[tk]["dizeler"].append(line)
    return {k: v for k, v in out.items() if v["kelimeler"]}


def korpus_tablosu(turkuler: list[dict]) -> list[dict]:
    rows = []
    for t in turkuler:
        for tk, v in soz_temalari(t.get("sozler", "")).items():
            rows.append({"id": t.get("id"), "tema": tk, "tema_ad": v["tema"],
                         "vurus": sum(v["kelimeler"].values()),
                         "dize": len(v["dizeler"])})
    return rows