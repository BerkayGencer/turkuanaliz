from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Tek Dosya Akademik Panel",
    page_icon="🎵",
    layout="wide",
)

STEP_TO_SEMITONE: Dict[str, int] = {
    "C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11
}
NOTE_NAMES_TR: List[str] = [
    "Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"
]
STOPWORDS_TR = {
    "ve", "ile", "de", "da", "ki", "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz",
    "için", "gibi", "kadar", "diye", "ama", "hem", "ya", "ey", "ah", "aman", "of", "uf",
    "var", "yok", "olan", "oldu", "olur", "dedi", "bana", "sana", "mi", "mı", "mu", "mü",
}
MAKAM_LISTESI = [
    "Uşşak", "Hüseyni", "Beyati", "Hicaz", "Rast", "Kürdi",
    "Buselik", "Segâh", "Hüzzam", "Saba", "Nihavend", "Nikriz", "Çargâh",
]


@dataclass(frozen=True)
class SongRecord:
    sira: int
    eser_adi: str
    lyrics: str
    corpus_note: str = ""


@dataclass(frozen=True)
class ThemeSpec:
    tema: str
    cerceve: str
    kokler: Tuple[str, ...]


@dataclass(frozen=True)
class CinsSpec:
    ad: str
    tur: str
    aeu_formul: str
    adimlar_12tet: Tuple[int, ...]
    genislik_yarim_ton: int


@dataclass
class XmlNote:
    sira: int
    midi: float
    nota_adi: str
    onset: float
    duration: float
    lyric_raw: str
    lyric_norm: str
    alter: float
    cents: float


@dataclass
class XmlParseResult:
    dosya_adi: str
    baslik: Optional[str]
    notalar: List[XmlNote] = field(default_factory=list)
    komali_nota_sayisi: int = 0
    donanim_alterleri: List[str] = field(default_factory=list)


def tr_lower(text: str) -> str:
    return (text or "").replace("İ", "i").replace("I", "ı").lower()


def normalize_token(token: str) -> str:
    return re.sub(r"[^\wçğıöşüâîû'\-]", "", tr_lower(token)).strip("'-")


def default_themes() -> List[ThemeSpec]:
    return [
        ThemeSpec("Aşk, Ayrılık ve Hasret", "Lirik Halk Şiiri", ("sevda", "yar", "hasret", "ayrılık", "gurbet", "ağla", "gönül", "canan", "efkar", "zar", "mecnun", "dert")),
        ThemeSpec("Tören, Kına ve Bellek", "İşlevsel Halkbilimi", ("kına", "gına", "düğün", "gelin", "ağıt", "semah", "halay", "haley", "nikah", "melek", "bindallı")),
        ThemeSpec("Doğa, Mekân ve Yöre", "Yerel Coğrafya Göstergebilimi", ("dağ", "ırmak", "kızılırmak", "bahçe", "bahça", "pınar", "punar", "yayla", "selvi", "çınar", "söğüt", "gül", "lale", "amasya", "zile", "merzifon", "fodullu", "tokat", "suvaz", "helvacı", "çakallar")),
        ThemeSpec("Dinî, Tasavvufi ve Öğüt", "Tekke/Alevi-Bektaşi Geleneği", ("hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabır", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa")),
        ThemeSpec("Mizah, Gündelik ve Tarih", "Gündelik Hayat & Taşlama", ("bulgur", "kömür", "elma", "armut", "üzüm", "nar", "kaynana", "gaynana", "koca", "asker", "atatürk", "türkiye", "soku", "halı", "kilim", "testi", "değirmen")),
    ]


def default_cins_library() -> List[CinsSpec]:
    return [
        CinsSpec("Çargâh Dörtlüsü", "Dörtlü", "T - T - B", (2, 2, 1), 5),
        CinsSpec("Buselik Dörtlüsü", "Dörtlü", "T - B - T", (2, 1, 2), 5),
        CinsSpec("Kürdî Dörtlüsü", "Dörtlü", "B - T - T", (1, 2, 2), 5),
        CinsSpec("Rast Dörtlüsü", "Dörtlü", "T - K - S", (2, 2, 1), 5),
        CinsSpec("Uşşak Dörtlüsü", "Dörtlü", "K - S - T", (2, 1, 2), 5),
        CinsSpec("Hicaz Dörtlüsü", "Dörtlü", "S - A - B", (1, 3, 1), 5),
        CinsSpec("Saba Dörtlüsü", "Dörtlü", "K - S - B", (2, 1, 1), 4),
        CinsSpec("Segâh Dörtlüsü", "Dörtlü", "S - T - K", (1, 2, 2), 5),
        CinsSpec("Çargâh Beşlisi", "Beşli", "T - T - B - T", (2, 2, 1, 2), 7),
        CinsSpec("Buselik Beşlisi", "Beşli", "T - B - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Kürdî Beşlisi", "Beşli", "B - T - T - T", (1, 2, 2, 2), 7),
        CinsSpec("Rast Beşlisi", "Beşli", "T - K - S - T", (2, 2, 1, 2), 7),
        CinsSpec("Hüseyni Beşlisi", "Beşli", "K - S - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Hicaz Beşlisi", "Beşli", "S - A - B - T", (1, 3, 1, 2), 7),
        CinsSpec("Muhayyer Beşlisi", "Beşli", "K - S - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Segâh Beşlisi", "Beşli", "S - T - K - T", (1, 2, 2, 2), 7),
    ]


def load_corpus_songs() -> List[SongRecord]:
    json_path = Path(__file__).with_name("corpus_48.json")
    if json_path.exists():
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        return [
            SongRecord(
                sira=int(item["sira"]),
                eser_adi=str(item["eser_adi"]),
                lyrics=str(item.get("lyrics", "")),
                corpus_note=str(item.get("corpus_note", "")),
            )
            for item in raw
        ]
    return [
        SongRecord(
            sira=1,
            eser_adi="ADEM HAVVA'YI YARATTI (Örnek — corpus_48.json bulunamadı)",
            lyrics="ADEM HAVVA'YI YARATTI HAK TEALADAN NIDA ERDI\nCENETTE DÜĞÜN ETTİLER ELİNE GINA YAKTILAR",
            corpus_note="Tam 48 eser için depo köküne corpus_48.json ekleyin.",
        )
    ]


def parse_musicxml(file_name: str, xml_bytes: bytes) -> XmlParseResult:
    root = ET.fromstring(xml_bytes)
    title_el = root.find(".//work/work-title")
    title = title_el.text.strip() if (title_el is not None and title_el.text) else None
    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML içinde <part> bulunamadı.")

    notes: List[XmlNote] = []
    key_alters: List[str] = []
    onset = 0.0
    divisions = 1.0
    coma_count = 0
    idx = 1

    for measure in part.findall("measure"):
        div_el = measure.find("attributes/divisions")
        if div_el is not None and div_el.text:
            try:
                divisions = max(1.0, float(div_el.text.strip()))
            except ValueError:
                pass
        for key_el in measure.findall("attributes/key"):
            ks, ka = key_el.find("key-step"), key_el.find("key-alter")
            if ks is not None and ka is not None and ks.text and ka.text:
                key_alters.append(f"{ks.text.strip()}:{ka.text.strip()}")

        for child in list(measure):
            if child.tag != "note":
                continue
            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            if child.find("rest") is not None:
                onset += q_dur
                continue
            pitch = child.find("pitch")
            if pitch is None:
                onset += q_dur
                continue
            st_el, oc_el, al_el = pitch.find("step"), pitch.find("octave"), pitch.find("alter")
            if st_el is None or oc_el is None or not st_el.text or not oc_el.text:
                onset += q_dur
                continue
            step = st_el.text.strip().upper()
            octv = int(oc_el.text.strip())
            alter = float(al_el.text.strip()) if (al_el is not None and al_el.text) else 0.0
            if abs(alter % 1.0) > 1e-3:
                coma_count += 1
            midi_val = (octv + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
            lyric_raw = " ".join(
                tx.text.strip()
                for ly in child.findall("lyric")
                for tx in [ly.find("text")]
                if tx is not None and tx.text and tx.text.strip()
            )
            m_int = int(round(midi_val))
            nota_adi = f"{NOTE_NAMES_TR[m_int % 12]}{(m_int // 12) - 1}"
            notes.append(
                XmlNote(
                    sira=idx,
                    midi=midi_val,
                    nota_adi=nota_adi,
                    onset=round(onset, 3),
                    duration=round(q_dur, 3),
                    lyric_raw=lyric_raw,
                    lyric_norm=tr_lower(lyric_raw),
                    alter=alter,
                    cents=round(alter * 100.0, 1),
                )
            )
            idx += 1
            onset += q_dur

    return XmlParseResult(
        dosya_adi=file_name,
        baslik=title,
        notalar=notes,
        komali_nota_sayisi=coma_count,
        donanim_alterleri=key_alters,
    )


def _match_cins_from_notes(notes: List[XmlNote], cins_lib: List[CinsSpec]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if len(notes) < 2:
        return None, None, None
    midis = [int(round(n.midi)) for n in notes]
    span = max(midis) - min(midis)
    steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    has_coma = any(abs(n.alter % 1.0) > 1e-3 for n in notes)
    mode_tag = "12-TET yaklaşık (koma var)" if has_coma else "12-TET yaklaşık"

    best_spec: Optional[CinsSpec] = None
    best_score = -1.0
    for spec in cins_lib:
        span_fit = max(0.0, 1.0 - abs(span - spec.genislik_yarim_ton) / 4.0)
        step_fit = (sum(1 for s in steps if s in spec.adimlar_12tet) / len(steps)) if steps else 0.0
        score = 0.55 * span_fit + 0.45 * step_fit
        if score > best_score:
            best_score = score
            best_spec = spec

    if best_spec is None or best_score < 0.45:
        return None, None, None
    return best_spec.ad, f"{best_spec.tur} ({best_spec.aeu_formul})", f"{mode_tag}, uyum={int(round(best_score * 100))}%"


def run_clean_analysis(
    selected_songs: List[SongRecord],
    assigned_makams: List[str],
    themes: List[ThemeSpec],
    cins_lib: List[CinsSpec],
    xml_result: Optional[XmlParseResult],
) -> pd.DataFrame:
    records: List[Dict[str, object]] = []
    assigned_str = ", ".join(assigned_makams) if assigned_makams else "Atanmadı"
    xml_notes = xml_result.notalar if xml_result else []

    for seq_no, song in enumerate(selected_songs, start=1):
        lines = [ln.strip() for ln in (song.lyrics or "").splitlines() if ln.strip()]
        for theme in themes:
            matched_tokens: List[str] = []
            evidence_lines: List[str] = []
            line_positions: List[float] = []

            for l_idx, line in enumerate(lines, start=1):
                tokens = [t for t in (normalize_token(tok) for tok in line.split()) if t and t not in STOPWORDS_TR]
                hits = [t for t in tokens if any(t.startswith(stem) for stem in theme.kokler)]
                if hits:
                    matched_tokens.extend(hits)
                    evidence_lines.append(f"[{l_idx}] {line}")
                    line_positions.append(float(l_idx))

            if not matched_tokens:
                continue

            aligned_notes: List[XmlNote] = []
            if xml_notes:
                token_set = set(matched_tokens)
                aligned_notes = [
                    n for n in xml_notes
                    if n.lyric_norm and any(tok in n.lyric_norm or n.lyric_norm in tok for tok in token_set)
                ]

            if aligned_notes:
                midi_ort: Optional[float] = round(float(np.mean([n.midi for n in aligned_notes])), 2)
                cins_ad, cins_detay, cins_not = _match_cins_from_notes(aligned_notes, cins_lib)
                nota_durumu = f"XML hizalı ({len(aligned_notes)} nota)"
                makam_durumu = assigned_str if assigned_makams else "XML var, makam atanmadı"
            else:
                midi_ort = None
                cins_ad = None
                cins_detay = None
                cins_not = "XML yok veya söz hizalanmadı; cins üretilmedi"
                nota_durumu = "Nota verisi yok"
                makam_durumu = "Makam üretilmedi (XML yok)"

            records.append({
                "dizi_no": seq_no,
                "turku_no": song.sira,
                "eser_adi": song.eser_adi,
                "tema": theme.tema,
                "eslesen_kelimeler": ", ".join(sorted(set(matched_tokens))),
                "kelime_gecis_n": len(matched_tokens),
                "dize_sira_ort": round(float(np.mean(line_positions)), 2),
                "midi_ort": midi_ort,
                "nota_durumu": nota_durumu,
                "atanan_makam": assigned_str,
                "makam_durumu": makam_durumu,
                "cins_adi": cins_ad or "—",
                "cins_turu": cins_detay or "—",
                "analiz_notu": cins_not,
                "kanit_dizeleri": " || ".join(evidence_lines),
            })

    return pd.DataFrame(records)


def main() -> None:
    st.title("🎵 TürküAnaliz — 48 Amasya Türküsü (Tek Dosya)")

    songs = load_corpus_songs()
    if len(songs) < 48:
        st.warning(f"Şu an {len(songs)} kayıt yüklü. Tam külliyat için `corpus_48.json` dosyasını `app.py` yanına koyun.")

    label_to_song = {f"{s.sira}. {s.eser_adi}": s for s in songs}
    labels = list(label_to_song.keys())

    with st.sidebar:
        selected_labels = st.multiselect("Türkü Seç (Çoklu)", labels, default=labels[:2])
        assigned_makams = st.multiselect("Makam Ata (Çoklu)", MAKAM_LISTESI, default=["Uşşak"])
        xml_file = st.file_uploader("MusicXML Yükle (.xml / .musicxml)", type=["xml", "musicxml"])

    if not selected_labels:
        st.info("Analiz için sol menüden en az bir türkü seçin.")
        return

    xml_result: Optional[XmlParseResult] = None
    if xml_file is not None:
        try:
            xml_result = parse_musicxml(xml_file.name, xml_file.getvalue())
            st.success(
                f"XML okundu: **{xml_result.dosya_adi}** | Nota: {len(xml_result.notalar)} | "
                f"Komalı nota: {xml_result.komali_nota_sayisi}"
            )
        except Exception as exc:
            st.error(f"MusicXML ayrıştırılamadı: {exc}")
            xml_result = None

    selected_songs = [label_to_song[lbl] for lbl in selected_labels]
    themes = default_themes()
    cins_lib = default_cins_library()
    df = run_clean_analysis(selected_songs, assigned_makams, themes, cins_lib, xml_result)

    if df.empty:
        st.info("Seçili türkülerde tanımlı tema kökleriyle eşleşen satır bulunmadı.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.markdown("### Tema Bazlı Özet (Ayrı Sütunlar)")
        for t_spec in themes:
            sub = df[df["tema"] == t_spec.tema]
            if sub.empty:
                continue
            st.subheader(t_spec.tema)
            c1, c2 = st.columns(2)
            with c1:
                fig, ax = plt.subplots(figsize=(6, 2.8))
                ax.bar(sub["eser_adi"], sub["kelime_gecis_n"], color="#1d4ed8")
                ax.set_ylabel("Kelime Geçişi (n)")
                ax.set_title("Güfte Eşleşme Sayısı")
                plt.xticks(rotation=25, ha="right")
                plt.tight_layout()
                st.pyplot(fig, clear_figure=True)
            with c2:
                xml_sub = sub.dropna(subset=["midi_ort"])
                if not xml_sub.empty:
                    fig2, ax2 = plt.subplots(figsize=(6, 2.8))
                    ax2.bar(xml_sub["eser_adi"], xml_sub["midi_ort"], color="#0f766e")
                    ax2.set_ylabel("MIDI Ortalaması")
                    ax2.set_title("XML Hizalı Perde Ortalaması")
                    plt.xticks(rotation=25, ha="right")
                    plt.tight_layout()
                    st.pyplot(fig2, clear_figure=True)
                else:
                    st.caption("XML hizalı nota yok; MIDI grafiği çizilmedi.")
            st.dataframe(sub, use_container_width=True, hide_index=True)

    with st.expander("Kaynak Notları (corpus_note — Analiz Dışı)"):
        for s in selected_songs:
            st.markdown(f"**{s.sira}. {s.eser_adi}:** {s.corpus_note or '(Not yok)'}")


if __name__ == "__main__":
    main()
