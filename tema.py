# -*- coding: utf-8 -*-
"""tema.py — söz düzeyi tema kodlaması.

On tema, türkü araştırmalarında yerleşik tasnif başlıklarından türetildi:
ağıt/ölüm, sevgi, ayrılık, gurbet/yol, doğa, düğün/kına, askerlik/vatan,
tasavvuf/erkân, iş/imece, mizah/yergi. Her temanın "dayanak" alanı makale
tablosunda kaynak sütunu olarak basılır.

Kodlama kuralı: dizeler kelimelere ayrılır, her kelime gövde karşılaştırmasıyla
(kok_eslesme) sözlükteki maddelerle eşlenir. Türkçe ek alan biçimler böylece
yakalanır; yanlış pozitifler elle denetlenmelidir.
"""

from __future__ import annotations

import re
import unicodedata

TEMALAR: dict[str, dict] = {
    "sevgi": {
        "ad": "Sevgi / sevgili / güzellik",
        "kelimeler": [
            "sevda", "sevdiğim", "sevgili", "sevdalı", "yar", "yarim", "yaren",
            "canan", "can", "gönül", "gül", "bülbül", "zülüf", "zilif", "saç",
            "kaş", "göz", "sürmeli", "nazlı", "naz", "dilber", "hub", "cemal",
            "ahu", "elma", "nar", "haleylim", "yandım", "yanıyom", "meyil",
            "divane", "mecnun", "serhoş", "güzel", "güzellik", "boy", "Endam",
            "sarı", "siyah", "örgü", "kekil", "yanağı", "dudak",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "ayrilik": {
        "ad": "Ayrılık / hasret / özlem",
        "kelimeler": [
            "ayrılık", "ayrılan", "ayrıldım", "firak", "hasret", "özlem",
            "gurbet", "elden", "el", "eller", "ağla", "ağlar", "yaş", "kan",
            "dert", "dertli", "efkar", "gam", "keder", "sabır", "dayanamıyom",
            "uyanamıyom", "yol", "gidiyom", "giden", "küs", "yalunuz",
            "yalınız", "kimsesiz", "mihnet", "arzu", "ferman", "yazgı",
        ],
        "dayanak": "Tema kodlaması + dize bazlı duygu çıkarımı",
    },
    "olum": {
        "ad": "Ölüm / ecel / derman",
        "kelimeler": [
            "ölüm", "ölüyom", "ölürsem", "ecel", "mezar", "kabir", "toprak",
            "cenaze", "derman", "dermansız", "lokman", "yara", "ağu", "zehir",
            "hazan", "hücre", "sabah", "yatsı", "imam", "helvacı", "ağıt",
            "ölmek", "canım", "ciger", "ciğer",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "goc_yol": {
        "ad": "Göç / yol / haberleşme",
        "kelimeler": [
            "göç", "göçü", "durna", "turna", "name", "mektup", "ilin", "oba",
            "yolcu", "gelin", "gurbete", "sıla", "katar", "menzil", "uğra",
            "haber", "selam", "kervan", "yolunuz", "bağdat",
        ],
        "dayanak": "Dize bazlı duygu çıkarımı + duygu sınıflandırma",
    },
    "doga": {
        "ad": "Doğa / mevsim / yayla",
        "kelimeler": [
            "dağ", "yayla", "yaylanın", "pınar", "çayır", "çimen", "bağ",
            "bahçe", "bahça", "üzüm", "nar", "selvi", "servi", "kavak", "çınar",
            "söğüt", "lale", "mercan", "koyun", "kuzu", "oğlak", "ay", "gün",
            "yel", "yağmur", "kar", "menevşe", "karanfil", "gül", "bülbül",
            "bağban", "değirmen", "harman", "gökyüzü", "dere", "kaya",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "dugun_gelin": {
        "ad": "Düğün / gelin / kına",
        "kelimeler": [
            "gelin", "kına", "düğün", "nikah", "duvak", "bindallı", "ilvanlı",
            "güveyi", "oğlan", "kaynana", "görüm", "yenge", "gaynata", "kız",
            "ana", "evlen", "gerdek", "kutlu", "yüzük", "kavil", "ikrar",
            "çeyiz", "halay", "oyun", "sema", "meclis",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "askerlik_vatan": {
        "ad": "Askerlik / silah / vatan",
        "kelimeler": [
            "asker", "tüfek", "martin", "gubur", "kılıç", "cida", "at", "bin",
            "padişah", "kolordu", "alay", "millet", "ordu", "mehmetçik", "er",
            "vurdular", "vuruldum", "savaş", "düşman", "bayrak", "cenk",
            "kurşun", "carcırum", "tugay",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "tasavvuf": {
        "ad": "Tasavvuf / erkân / nefes",
        "kelimeler": [
            "pir", "semah", "hak", "hakk", "melek", "cennet", "firdevs", "imam",
            "şah", "erenler", "kırklar", "cem", "ikrar", "abdal", "nefes",
            "divan", "dolu", "şarap", "mest", "zahid", "kamil", "arif", "sır",
            "meydan", "secde", "muhammet", "mustafa", "ali", "hasan", "hüseyin",
            "hacı bektaş", "balım", "küntü kenz", "tecelli", "aşina",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "is_imece": {
        "ad": "İş / imece / gündelik yaşam",
        "kelimeler": [
            "bulgur", "kaynat", "değirmen", "tarla", "söğüt", "ekin", "orak",
            "biç", "sağ", "inek", "testi", "küp", "güğüm", "odun", "köz",
            "mangal", "terzi", "liba", "dokuy", "kilim", "halı", "soku",
            "elma", "pazar", "çuval", "kağnı", "düven", "sürü", "çoban",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "mizah_yergi": {
        "ad": "Mizah / yergi / toplumsal eleştiri",
        "kelimeler": [
            "kedi", "ciğer", "dallike", "beyhude", "cahil", "nadan", "mürai",
            "hilebaz", "zalim", "felek", "kahpe", "gammaz", "muhbir", "kaynana",
            "görüm", "alay", "maskara", "delil", "divane", "hezeran",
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
    """Türkçe ek alan biçimler için gövde karşılaştırması."""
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
    """Her tema için eşleşen kelimeler, dizeler ve vuruş sayısı."""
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
    """48 türkü için tema frekansları — (tema, türkü id) bazında."""
    satirlar_ = []
    for t in turkuler:
        temalar = soz_temalari(t.get("sozler", ""))
        for tk, v in temalar.items():
            satirlar_.append({
                "id": t.get("id"),
                "tema": tk,
                "tema_ad": v["tema"],
                "vurus": sum(v["kelimeler"].values()),
                "dize": len(v["dizeler"]),
            })
    return satirlar_