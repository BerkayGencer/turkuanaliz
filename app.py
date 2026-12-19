# app.py — Amasya Türküleri Etnomüzikolojik & Metinsel Analiz Stüdyosu
from __future__ import annotations

import io
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Amasya Türküleri — Etnomüzikolojik Analiz",
    page_icon="🎼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Temiz, yüksek kontrastlı akademik renk paleti
THEME_PALETTE: dict[str, str] = {
    "Aşk, Ayrılık ve Hasret": "#2B5B84",
    "Tören, Kına ve Bellek": "#8C4A5E",
    "Doğa, Coğrafya ve Yol": "#2F6F5E",
    "İnanç, Ahlak ve Hikmet": "#7A5C2E",
    "Toplumsal Yaşam ve Mizah": "#4D5D73",
}

# Türkçe kök/sözcük tabanlı tematik sözlük (ASCII'ye indirgemeden, sınır kontrollü)
THEMATIC_LEXICON: dict[str, list[str]] = {
    "Aşk, Ayrılık ve Hasret": [
        "sevda", "yar", "yâr", "aşk", "hasret", "ayrılık", "gözyaşı", "göz",
        "sızı", "efkar", "efkâr", "bülbül", "gül", "viran", "kader",
    ],
    "Tören, Kına ve Bellek": [
        "kına", "düğün", "gelin", "güvey", "halay", "davul", "zurna", "ağıt",
        "oyun", "mendil", "çeyiz", "bayram", "saçı",
    ],
    "Doğa, Coğrafya ve Yol": [
        "dağ", "ova", "ırmak", "yeşilırmak", "su", "yol", "yayla", "kar",
        "orman", "bağ", "bahçe", "taş", "harman", "amasya", "çorum", "tokat",
    ],
    "İnanç, Ahlak ve Hikmet": [
        "hak", "allah", "kul", "pir", "derviş", "nefes", "dünya", "ölüm",
        "sabır", "dua", "adem", "havva", "iman", "nasip",
    ],
    "Toplumsal Yaşam ve Mizah": [
        "muhtar", "ağa", "köy", "ekmek", "çoban", "asker", "gurbet", "para",
        "komşu", "meclis", "destan",
    ],
}

# Arel-Ezgi-Uzdilek (AEU) referanslı temel karar/seyir ipuçları (küçük harf, yazım tutarlı)
MAKAM_HINTS: dict[str, list[str]] = {
    "hüseynî": ["A4", "E4", "D4", "C4", "B3"],
    "uşşâk": ["A4", "G4", "F4", "E4", "D4"],
    "rast": ["G4", "A4", "B4", "C5", "D5"],
    "hicaz": ["D4", "Eb4", "F#4", "G4", "A4"],
    "segâh": ["B4", "C5", "D5", "E5"],
    "nihavend": ["C5", "Bb4", "Ab4", "G4", "F4"],
}

TR_LOWER_MAP = str.maketrans({"I": "ı", "İ": "i"})


def tr_lower(text: str) -> str:
    return text.translate(TR_LOWER_MAP).lower()


def tokenize_tr(text: str) -> list[str]:
    cleaned = re.sub(r"[^\wçğıöşüâîûÇĞİÖŞÜÂÎÛ\s'-]", " ", tr_lower(text))
    return [tok.strip("'-") for tok in cleaned.split() if len(tok.strip("'-")) >= 2]


def detect_themes(lyrics: str) -> dict[str, Any]:
    tokens = tokenize_tr(lyrics)
    token_set = set(tokens)
    scores: dict[str, int] = {}
    matched_terms: dict[str, list[str]] = {}

    for theme, keywords in THEMATIC_LEXICON.items():
        hits: list[str] = []
        for kw in keywords:
            kw_l = tr_lower(kw)
            # Tam sözcük veya Türkçe çekim eki öneki eşleşmesi (kına -> kınası/kınalı, gina üretmez)
            if any(tok == kw_l or tok.startswith(kw_l) for tok in token_set):
                hits.append(kw_l)
        scores[theme] = len(hits)
        matched_terms[theme] = sorted(set(hits))

    primary_theme = max(scores, key=lambda k: (scores[k], k))
    if scores[primary_theme] == 0:
        primary_theme = "Toplumsal Yaşam ve Mizah"

    return {
        "primary_theme": primary_theme,
        "scores": scores,
        "matched_terms": matched_terms,
    }


@dataclass
class TurküRecord:
    id: int
    title: str
    region: str = "Amasya"
    source_type: str = "Gömülü Örnek"
    lyrics: str = ""
    usul_hint: str = "Belirtilmemiş"
    notes_pitch_classes: list[str] = field(default_factory=list)
    alter_values: list[float] = field(default_factory=list)
    measure_count: int = 0
    time_signature: str = "—"

    @property
    def koma_note_count(self) -> int:
        return sum(1 for a in self.alter_values if abs(a) not in (0.0, 1.0))

    @property
    def candidate_makam(self) -> str:
        if not self.notes_pitch_classes:
            return "Metinsel Kayıt (Nota Yok)"
        pc_set = set(self.notes_pitch_classes)
        best_makam, best_overlap = "Belirsiz / Karma", 0
        for makam, ref in MAKAM_HINTS.items():
            overlap = len(pc_set.intersection(ref))
            if overlap > best_overlap:
                best_makam, best_overlap = makam, overlap
        return f"{best_makam} (aday)" if best_overlap >= 2 else "Belirsiz / Karma"


def parse_musicxml_bytes(data: bytes, fallback_title: str, record_id: int) -> TurküRecord:
    root = ET.fromstring(data)
    work_title = root.findtext(".//work/work-title") or root.findtext(".//movement-title") or fallback_title

    pitch_classes: list[str] = []
    alters: list[float] = []
    lyrics_chunks: list[str] = []

    for note in root.findall(".//note"):
        if note.find("rest") is not None:
            continue
        step = note.findtext("pitch/step")
        octave = note.findtext("pitch/octave")
        alter_txt = note.findtext("pitch/alter")
        alter_val = float(alter_txt) if alter_txt is not None else 0.0
        alters.append(alter_val)

        if step and octave:
            acc_suffix = ""
            if alter_val == 1.0:
                acc_suffix = "#"
            elif alter_val == -1.0:
                acc_suffix = "b"
            elif alter_val != 0.0:
                acc_suffix = f"({alter_val:+.2f})"
            pitch_classes.append(f"{step}{acc_suffix}{octave}")

        for lyric_el in note.findall(".//lyric/text"):
            if lyric_el.text and lyric_el.text.strip():
                lyrics_chunks.append(lyric_el.text.strip())

    measures = root.findall(".//measure")
    beats = root.findtext(".//attributes/time/beats")
    beat_type = root.findtext(".//attributes/time/beat-type")
    time_sig = f"{beats}/{beat_type}" if beats and beat_type else "—"

    # Hece birleştirmesinde kaba boşluk temizliği
    lyrics_text = " ".join(lyrics_chunks).replace(" - ", "-").strip()
    if not lyrics_text:
        lyrics_text = "XML içinde gömülü söz bulunamadı; metin panelinden ekleyebilirsiniz."

    return TurküRecord(
        id=record_id,
        title=work_title.strip(),
        source_type="MusicXML Yükleme",
        lyrics=lyrics_text,
        notes_pitch_classes=pitch_classes,
        alter_values=alters,
        measure_count=len(measures),
        time_signature=time_sig,
    )


def default_corpus() -> list[TurküRecord]:
    # 48 eserlik külliyatın tam XML/metin seti dışarıdan yüklendiğinde otomatik birleşir;
    # burada çekirdek örnek kayıtlar yer alır.
    samples = [
        (
            1,
            "Adem Havva'yı Yarattı",
            "İlahi / İnanç",
            "Adem Havva'yı yarattı, hak yoluna çağırdı, kul olan sabırla pirini aradı.",
            "Sofyan / Nim Sofyan",
            ["D4", "E4", "F#4", "G4", "A4"],
            [0.0, 0.0, 1.0, 0.0, 0.0],
            24,
            "4/4",
        ),
        (
            2,
            "Yeşilırmak Boyunca",
            "Coğrafya / Hasret",
            "Yeşilırmak boyunca uzanır yollar, Amasya'nın bağlarında eser serin yeller.",
            "Düyek",
            ["A4", "G4", "F4", "E4", "D4"],
            [0.0, 0.0, 0.0, -0.55, 0.0],
            32,
            "8/8",
        ),
        (
            3,
            "Kına Gecesi Türküsü",
            "Tören",
            "Kınayı getir anam, elime yaksınlar, düğün evinde halaylar kalksın.",
            "Aksak",
            ["A4", "E4", "D4", "C4", "B3"],
            [0.0, 0.0, 0.0, 0.0, -0.55],
            28,
            "9/8",
        ),
    ]
    return [
        TurküRecord(
            id=i,
            title=t,
            source_type="Gömülü Çekirdek",
            lyrics=lyr,
            usul_hint=usul,
            notes_pitch_classes=pcs,
            alter_values=alts,
            measure_count=m,
            time_signature=ts,
        )
        for i, t, _, lyr, usul, pcs, alts, m, ts in samples
    ]


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; }
        .theme-badge {
            display: inline-block;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
            color: #ffffff;
            margin-bottom: 0.4rem;
        }
        .lyric-box {
            background: #f8f9fb;
            border-left: 4px solid #2B5B84;
            padding: 0.85rem 1rem;
            border-radius: 0.35rem;
            line-height: 1.55;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    inject_styles()

    if "corpus" not in st.session_state:
        st.session_state.corpus = default_corpus()

    st.title("Amasya Türküleri — Etnomüzikolojik Analiz Stüdyosu")
    st.caption(
        "TRT repertuvarı ve saha kayıtları için makam/perde adaylığı, koma duyarlılığı ve "
        "söz tematik/göstergebilimsel inceleme paneli (UTF-8 güvenli)."
    )

    with st.sidebar:
        st.header("Külliye & Veri Kaynağı")
        uploaded_files = st.file_uploader(
            "MusicXML / XML dosyaları yükle",
            type=["musicxml", "xml"],
            accept_multiple_files=True,
        )
        if uploaded_files:
            existing_titles = {r.title for r in st.session_state.corpus}
            next_id = max((r.id for r in st.session_state.corpus), default=0) + 1
            for uf in uploaded_files:
                try:
                    rec = parse_musicxml_bytes(uf.getvalue(), uf.name, next_id)
                    if rec.title not in existing_titles:
                        st.session_state.corpus.append(rec)
                        existing_titles.add(rec.title)
                        next_id += 1
                except ET.ParseError as exc:
                    st.error(f"{uf.name} ayrıştırılamadı: {exc}")

        corpus: list[TurküRecord] = st.session_state.corpus
        titles = [f"{r.id}. {r.title}" for r in corpus]
        selected_labels = st.multiselect(
            "Analiz kapsamındaki türküler",
            options=titles,
            default=titles,
        )
        selected_ids = {int(lbl.split(".", 1)[0]) for lbl in selected_labels}
        active_records = [r for r in corpus if r.id in selected_ids] or corpus

        st.divider()
        theme_filter = st.multiselect(
            "Tema filtresi",
            options=list(THEME_PALETTE.keys()),
            default=list(THEME_PALETTE.keys()),
        )

    # Analiz satırlarını üret
    rows: list[dict[str, Any]] = []
    details_map: dict[int, dict[str, Any]] = {}

    for rec in active_records:
        theme_info = detect_themes(rec.lyrics)
        p_theme = theme_info["primary_theme"]
        if p_theme not in theme_filter:
            continue

        matched_flat = sorted({t for terms in theme_info["matched_terms"].values() for t in terms})
        rows.append(
            {
                "No": rec.id,
                "Eser": rec.title,
                "Tema": p_theme,
                "Makam Adayı": rec.candidate_makam,
                "Usul / Ölçü": f"{rec.usul_hint} ({rec.time_signature})",
                "Ölçü Sayısı": rec.measure_count,
                "Koma Notası": rec.koma_note_count,
                "Kaynak": rec.source_type,
                "Eşleşen Sözcükler": ", ".join(matched_flat) if matched_flat else "—",
            }
        )
        details_map[rec.id] = {
            "record": rec,
            "theme_info": theme_info,
        }

    df = pd.DataFrame(rows)

    # Üst KPI şeridi
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Aktif Eser", len(df))
    c2.metric("Toplam Ölçü", int(df["Ölçü Sayısı"].sum()) if not df.empty else 0)
    c3.metric("Koma İçeren Nota", int(df["Koma Notası"].sum()) if not df.empty else 0)
    c4.metric("Baskın Tema", df["Tema"].mode().iloc[0] if not df.empty else "—")

    tab_overview, tab_makam, tab_semantics, tab_export = st.tabs(
        [
            "Külliyat Özeti",
            "Makam & Perde Laboratuvarı",
            "Tematik & Göstergebilimsel Ağ",
            "Dışa Aktarım",
        ]
    )

    with tab_overview:
        if df.empty:
            st.info("Seçili filtrelere uyan türkü bulunamadı.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

            st.subheader("Tema Dağılımı")
            theme_counts = df["Tema"].value_counts().rename_axis("Tema").reset_index(name="Eser Sayısı")
            st.bar_chart(theme_counts.set_index("Tema"))

    with tab_makam:
        if not details_map:
            st.info("İncelenecek kayıt yok.")
        else:
            choice_id = st.selectbox(
                "Eser seçin",
                options=list(details_map.keys()),
                format_func=lambda i: f"{i}. {details_map[i]['record'].title}",
            )
            rec = details_map[choice_id]["record"]
            t_info = details_map[choice_id]["theme_info"]
            color = THEME_PALETTE.get(t_info["primary_theme"], "#2B5B84")

            st.markdown(
                f'<span class="theme-badge" style="background:{color};">{t_info["primary_theme"]}</span>',
                unsafe_allow_html=True,
            )
            st.markdown(f'<div class="lyric-box"><strong>Söz / Metin:</strong> {rec.lyrics}</div>', unsafe_allow_html=True)

            col_a, col_b = st.columns(2)
            with col_a:
                st.write("**Perde / Ses Sınıfları (ilk 40):**")
                st.write(", ".join(rec.notes_pitch_classes[:40]) or "Kayıtlı nota yok.")
            with col_b:
                st.write("**Alterasyon Dağılımı:**")
                if rec.alter_values:
                    alt_df = pd.Series(rec.alter_values).value_counts().sort_index()
                    st.bar_chart(alt_df)
                else:
                    st.caption("Alterasyon verisi yok.")

    with tab_semantics:
        if not details_map:
            st.info("Göstergebilimsel özet için kayıt seçin.")
        else:
            agg_scores: dict[str, int] = {k: 0 for k in THEMATIC_LEXICON}
            for item in details_map.values():
                for theme, sc in item["theme_info"]["scores"].items():
                    agg_scores[theme] += sc

            score_df = pd.DataFrame(
                [{"Tema": k, "Sözlük Vurgusu": v} for k, v in agg_scores.items()]
            ).sort_values("Sözlük Vurgusu", ascending=False)
            st.dataframe(score_df, use_container_width=True, hide_index=True)

            with st.expander("Eser Bazlı Eşleşen Sözcükler (Denetim)"):
                for rec_id, item in details_map.items():
                    rec = item["record"]
                    terms = item["theme_info"]["matched_terms"]
                    formatted = "; ".join(
                        f"{th}: {', '.join(ws)}" for th, ws in terms.items() if ws
                    )
                    st.write(f"**{rec_id}. {rec.title}** — {formatted or 'Eşleşme yok'}")

    with tab_export:
        if df.empty:
            st.info("Dışa aktarılacak veri yok.")
        else:
            csv_buf = io.StringIO()
            df.to_csv(csv_buf, index=False)
            st.download_button(
                "Analiz Tablosunu İndir (CSV - UTF-8)",
                data=csv_buf.getvalue().encode("utf-8-sig"),
                file_name="amasya_turkuleri_analiz.csv",
                mime="text/csv",
            )

            json_payload = [
                {
                    "id": r.id,
                    "title": r.title,
                    "region": r.region,
                    "usul_hint": r.usul_hint,
                    "time_signature": r.time_signature,
                    "measure_count": r.measure_count,
                    "koma_note_count": r.koma_note_count,
                    "candidate_makam": r.candidate_makam,
                    "theme_analysis": details_map[r.id]["theme_info"],
                }
                for r in active_records
                if r.id in details_map
            ]
            st.download_button(
                "Tam JSON Raporunu İndir",
                data=json.dumps(json_payload, ensure_ascii=False, indent=2).encode("utf-8"),
                file_name="amasya_turkuleri_rapor.json",
                mime="application/json",
            )


if __name__ == "__main__":
    main()
