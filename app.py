from __future__ import annotations

import json
import traceback
from pathlib import Path
from typing import List

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Temiz Analiz Paneli",
    page_icon="🎵",
    layout="wide",
)

try:
    from analysis_engine import (
        SongRecord,
        default_cins_library,
        default_themes,
        parse_musicxml,
        run_clean_analysis,
    )
except Exception:
    st.error("`analysis_engine.py` içe aktarılamadı. Dosyanın `app.py` ile aynı klasörde olduğunu kontrol edin.")
    st.code(traceback.format_exc())
    st.stop()


MAKAM_LISTESI = [
    "Uşşak", "Hüseyni", "Beyati", "Hicaz", "Rast", "Kürdi",
    "Buselik", "Segâh", "Hüzzam", "Saba", "Nihavend", "Nikriz", "Çargâh",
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
    # Dosya yoksa uygulama beyaz kalmasın diye minimum örnek kayıt döndür
    return [
        SongRecord(
            sira=1,
            eser_adi="ADEM HAVVA'YI YARATTI (Örnek — corpus_48.json bulunamadı)",
            lyrics="ADEM HAVVA'YI YARATTI HAK TEALADAN NIDA ERDI CENETTE DÜĞÜN ETTİLER",
            corpus_note="Tam 48 eser için klasöre corpus_48.json ekleyin.",
        )
    ]


def main() -> None:
    st.title("🎵 TürküAnaliz — 48 Amasya Türküsü (Sıfır Uydurma Çekirdek)")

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

    xml_result = None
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
