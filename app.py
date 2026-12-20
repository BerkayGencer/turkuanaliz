# -*- coding: utf-8 -*-
"""Amasya Türküleri — Tema ve Makam Analiz Uygulaması.

Çalıştırma:
    pip install -r requirements.txt
    streamlit run app.py

Dosya düzeni (hepsi aynı klasörde):
    app.py, nazariye.py, tema.py, musicxml.py, analiz.py, veri.json, nota/
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analiz
import musicxml
import nazariye
import tema

BURASI = Path(__file__).resolve().parent
VERI_YOLU = BURASI / "veri.json"

st.set_page_config(page_title="Amasya Türküleri Analizi",
                   page_icon="🎵", layout="wide")


# --------------------------------------------------------------- yardımcılar
@st.cache_data(show_spinner=False)
def veri_yukle(yol: str, mtime: float) -> dict:
    """mtime önbellek anahtarı: veri.json her kaydedildiğinde tazelenir."""
    p = Path(yol)
    if not p.exists():
        return {"turkuler": [], "_hata": f"{p.name} bulunamadı."}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as hata:
        return {"turkuler": [], "_hata": (
            f"{p.name} okunamadı — satır {hata.lineno}, kolon {hata.colno}: "
            f"{hata.msg}. Yaygın nedeni: dosyada birden fazla JSON nesnesi ya "
            f"da kapanış parantezinden sonra fazladan metin.")}


@st.cache_data(show_spinner=False)
def perde_tablosu() -> pd.DataFrame:
    return pd.DataFrame(nazariye.perde_tablosu())


def dizi_al(turku: dict) -> list[str]:
    if turku.get("dizi"):
        return list(turku["dizi"])
    return nazariye.dizi(turku["makam"])


def dizi_cercevesi(dizi: list[str]) -> pd.DataFrame:
    karar = dizi[0]
    return pd.DataFrame([
        {"Sıra": i, "Perde": p, "Karara göre koma": nazariye.koma_farki(karar, p)}
        for i, p in enumerate(dizi, start=1)
    ])


def tema_ortalamalari(kelime_df: pd.DataFrame) -> pd.DataFrame:
    if kelime_df is None or kelime_df.empty:
        return pd.DataFrame()
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    df = df.explode("tema").dropna(subset=["tema"])
    if df.empty:
        return pd.DataFrame()
    g = df.groupby("tema").agg(
        n=("derece", "size"),
        ort_derece=("derece", "mean"),
        ss_derece=("derece", "std"),
        ort_koma=("koma", "mean"),
        ss_koma=("koma", "std"),
    ).reset_index()
    g["tema_ad"] = g["tema"].map(lambda k: tema.TEMALAR[k]["ad"])
    g[["ss_derece", "ss_koma"]] = g[["ss_derece", "ss_koma"]].fillna(0.0)
    return g.sort_values("ort_derece", ascending=False)


def cubuk_grafik(g: pd.DataFrame, eksen: str, hata: str, etiket: str,
                 renk: str, baslik: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=g["tema_ad"], y=g[eksen],
                         error_y=dict(type="data", array=g[hata], visible=True),
                         marker_color=renk))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=50, b=10),
                      showlegend=False, yaxis_title=etiket, title=baslik)
    return fig


def tema_cesni_tablosu(kelime_df: pd.DataFrame, tk: str) -> pd.DataFrame:
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    df = df.explode("tema")
    alt = df[df["tema"] == tk]
    if alt.empty:
        return pd.DataFrame()
    esles = analiz.cesni_esles(alt["perde"].tolist())
    if not esles:
        return pd.DataFrame()
    return pd.DataFrame(esles).head(10)


# --------------------------------------------------------------------- giriş
def main():
    mtime = VERI_YOLU.stat().st_mtime if VERI_YOLU.exists() else 0.0
    veri = veri_yukle(str(VERI_YOLU), mtime)
    turkuler = veri.get("turkuler", [])

    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    if veri.get("_hata"):
        st.error(veri["_hata"])

    if getattr(nazariye, "DOGRULANDI", True) is False:
        st.warning(
            "Perde ızgarası ve çeşni kütüphanesi **doğrulanmadı** "
            "(`nazariye.DOGRULANDI = False`). Koma değerlerini kaynağınla "
            "karşılaştırmadan makaleye sayı olarak aktarma.")

    if not turkuler:
        st.info("`veri.json` bulunamadı ya da boş. Aşağıdan yükleyebilirsin.")
        yuklenen = st.file_uploader("veri.json yükle", type=["json"])
        if yuklenen is not None:
            try:
                veri = json.loads(yuklenen.getvalue().decode("utf-8-sig"))
                turkuler = veri.get("turkuler", [])
            except json.JSONDecodeError as hata:
                st.error(f"JSON okunamadı — satır {hata.lineno}: {hata.msg}")
        if not turkuler:
            st.stop()

    adlar = [f"{t['id']:02d} · {t['adi']} ({t.get('makam', '—')})"
             for t in turkuler]
    secim = st.sidebar.selectbox("Türkü seç", adlar)
    turku = turkuler[adlar.index(secim)]

    st.sidebar.markdown(
        f"**Makam:** {turku.get('makam', '—')}  \n"
        f"**Karar:** {turku.get('karar') or '—'}  \n"
        f"**Dize:** {len(tema.satirlar(turku.get('sozler', '')))}")
    if turku.get("ikincil_makam"):
        st.sidebar.markdown(f"**İkincil makam:** {turku['ikincil_makam']}")
    st.sidebar.divider()

    with st.sidebar.expander("Veri denetimi"):
        bilinen = {m.casefold() for m in nazariye.MAKAMLAR}
        eksik_soz = [t["id"] for t in turkuler if not t.get("sozler")]
        eksik_nota = [t["id"] for t in turkuler
                      if t.get("musicxml") and not (BURASI / t["musicxml"]).exists()]
        bilinmeyen = []
        for t in turkuler:
            for anahtar in ("makam", "ikincil_makam"):
                m = t.get(anahtar)
                if m and m.casefold() not in bilinen:
                    bilinmeyen.append(f"{t['id']:02d} · {m}")
        st.write(f"Kayıt sayısı: **{len(turkuler)}**")
        st.write("Sözü boş: " + (", ".join(map(str, eksik_soz)) or "—"))
        st.write("Nota dosyası yok: " + (", ".join(map(str, eksik_nota)) or "—"))
        st.write("Tanınmayan makam: " + ("; ".join(bilinmeyen) or "—"))
        if st.button("Önbelleği temizle"):
            st.cache_data.clear()
            st.rerun()

    try:
        dizi = dizi_al(turku)
    except KeyError:
        st.error(f"`{turku.get('makam')}` makamı `nazariye.MAKAMLAR` içinde yok.")
        st.stop()

    soz_tema = tema.soz_temalari(turku.get("sozler", ""))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Makam", turku.get("makam", "—"))
    c2.metric("Dizi perdesi", len(dizi))
    c3.metric("Tespit edilen tema", len(soz_tema))
    c4.metric("Tema vuruşu",
              sum(sum(v["kelimeler"].values()) for v in soz_tema.values()))

    t_dizi, t_soz, t_nota, t_cesni, t_yontem = st.tabs(
        ["Makam dizisi", "Tema analizi (söz)", "Nota analizi (MusicXML)",
         "Çeşni kütüphanesi", "Yöntem"])

    # ------------------------------------------------------- makam dizisi
    with t_dizi:
        st.subheader(f"{turku.get('makam', '—')} dizisi — pesten tize")
        st.dataframe(dizi_cercevesi(dizi), hide_index=True)

        st.markdown("**Diziyi oluşturan çeşniler**")
        dilimler = analiz.cesni_esles(dizi)
        if dilimler:
            st.dataframe(pd.DataFrame(dilimler), hide_index=True)
        else:
            st.info("Bu dizi için çeşni eşleşmesi bulunamadı.")

        with st.expander("Perde ızgarası"):
            st.dataframe(perde_tablosu(), hide_index=True)

    # ---------------------------------------------------------- söz teması
    with t_soz:
        st.subheader("Söz düzeyi tema kodlaması")
        if not soz_tema:
            st.info("Sözlükteki temalara denk gelen kelime bulunamadı.")
        for tk, v in sorted(soz_tema.items(),
                            key=lambda x: -sum(x[1]["kelimeler"].values())):
            vurus = sum(v["kelimeler"].values())
            with st.expander(f"{v['tema']} — {vurus} vuruş, "
                             f"{len(v['dizeler'])} dize"):
                st.write("**Anahtar kelimeler:** " + ", ".join(
                    f"{k} ({n})" for k, n in
                    sorted(v["kelimeler"].items(), key=lambda x: -x[1])))
                st.caption("Dayanak: " + tema.TEMALAR[tk]["dayanak"])
                st.write("**Dizeler**")
                for d in v["dizeler"][:8]:
                    st.write("· " + d)

        if soz_tema:
            st.markdown("### Tema vuruş frekansları")
            st.dataframe(pd.DataFrame([
                {"Tema": v["tema"], "Vuruş": sum(v["kelimeler"].values()),
                 "Farklı kelime": len(v["kelimeler"]),
                 "Dize": len(v["dizeler"])}
                for v in soz_tema.values()
            ]).sort_values("Vuruş", ascending=False), hide_index=True)

        if len(turkuler) > 1:
            with st.expander("Korpus düzeyinde tema frekansları (48 türkü)"):
                kdf = pd.DataFrame(tema.korpus_tablosu(turkuler))
                if not kdf.empty:
                    ozet = (kdf.groupby(["tema", "tema_ad"])
                            .agg(turku_sayisi=("id", "nunique"),
                                 vurus=("vurus", "sum"))
                            .reset_index()
                            .sort_values("turku_sayisi", ascending=False))
                    ozet["oran_%"] = (100 * ozet["turku_sayisi"]
                                      / len(turkuler)).round(1)
                    st.dataframe(ozet.rename(columns={
                        "tema": "Anahtar", "tema_ad": "Tema",
                        "turku_sayisi": "Türkü sayısı"}), hide_index=True)

    # --------------------------------------------------------- nota analizi
    with t_nota:
        st.subheader("MusicXML nota analizi")
        varsayilan = turku.get("musicxml")
        if varsayilan and (BURASI / varsayilan).exists():
            st.success(f"Kayıtlı nota bulundu: `{varsayilan}`")

        yuklenen = st.file_uploader("MusicXML / XML / MXL yükle",
                                    type=["xml", "musicxml", "mxl"])
        yontem = "lyric"
        if st.checkbox("Lyric etiketi yoksa sezgisel hizalama kullan (deneysel)"):
            yontem = "sezgi"

        kaynak = None
        if yuklenen is not None:
            kaynak = yuklenen.getvalue()
        elif varsayilan and (BURASI / varsayilan).exists():
            kaynak = BURASI / varsayilan

        if kaynak is None:
            st.info("Analiz için bir MusicXML dosyası yükle.")
        else:
            try:
                nota = musicxml.parse(kaynak)
            except Exception as hata:                     # noqa: BLE001
                st.error(f"Dosya ayrıştırılamadı: {hata}")
                st.stop()

            st.write(f"**{len(nota['notes'])} nota** ayrıştırıldı. "
                     f"Lyric: {'var' if nota.get('has_lyrics') else 'yok'}")
            for u in nota.get("uyarilar", []):
                st.warning(u)

            try:
                kelime_df = analiz.nota_tablosu(
                    nota, dizi, yontem=yontem, sozler=turku.get("sozler", ""))
            except Exception as hata:                     # noqa: BLE001
                st.error(f"Analiz çalışmadı: {hata}")
                st.stop()

            if kelime_df is None or kelime_df.empty:
                st.info("Hizalanmış kelime–nota çifti üretilemedi.")
            else:
                st.markdown("**Kelime → nota hizalaması (ilk 30 satır)**")
                st.dataframe(kelime_df.head(30), hide_index=True)

                st.markdown("**Hizalama kalitesi**")
                st.dataframe(analiz.hizalama_raporu(kelime_df), hide_index=True)

                g = tema_ortalamalari(kelime_df)
                if g.empty:
                    st.info("Nota hizalaması ile tema sözlüğü kesişmedi.")
                else:
                    st.markdown("### Tema bazlı nota ortalamaları")
                    st.dataframe(g[["tema_ad", "n", "ort_derece", "ss_derece",
                                    "ort_koma", "ss_koma"]].rename(columns={
                        "tema_ad": "Tema", "n": "Nota sayısı",
                        "ort_derece": "Ort. dizi derecesi",
                        "ss_derece": "SS (derece)", "ort_koma": "Ort. koma",
                        "ss_koma": "SS (koma)"}), hide_index=True)

                    st.plotly_chart(cubuk_grafik(
                        g, "ort_derece", "ss_derece",
                        "Ortalama dizi derecesi", "#4c72b0",
                        "Tema bazlı nota ortalamaları"))
                    st.plotly_chart(cubuk_grafik(
                        g, "ort_koma", "ss_koma", "Karardan uzaklık (koma)",
                        "#dd8452", "Tema bazlı koma ortalamaları"))

                    kutu = kelime_df.copy()
                    kutu["tema"] = kutu["kelime"].apply(tema.tema_bul)
                    kutu = kutu.explode("tema").dropna(subset=["tema"])
                    if not kutu.empty:
                        fig = go.Figure()
                        for tk, alt in kutu.groupby("tema"):
                            fig.add_trace(go.Box(y=alt["derece"], name=tk,
                                                 boxpoints="all", jitter=0.4))
                        fig.update_layout(height=420, showlegend=False,
                                          yaxis_title="Dizi derecesi",
                                          title="Tema bazlı dağılım")
                        st.plotly_chart(fig)

                    st.markdown("### Tema → dörtlü / beşli eşleşmesi")
                    for tk in sorted(soz_tema,
                                     key=lambda x: -sum(soz_tema[x]["kelimeler"].values())):
                        with st.expander(tema.TEMALAR[tk]["ad"]):
                            alt_g = g[g["tema"] == tk]
                            if not alt_g.empty:
                                s = alt_g.iloc[0]
                                st.write(
                                    f"**Ortalama:** {s['ort_derece']:.2f}. derece "
                                    f"(SS {s['ss_derece']:.2f}) · "
                                    f"{s['ort_koma']:.1f} koma "
                                    f"(SS {s['ss_koma']:.1f}) · n = {int(s['n'])}")
                            cdf = tema_cesni_tablosu(kelime_df, tk)
                            if cdf.empty:
                                st.caption("Bu tema için çeşni eşleşmesi yok.")
                            else:
                                st.dataframe(cdf, hide_index=True)

                    st.download_button(
                        "Analiz tablosunu CSV indir",
                        kelime_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"{turku['id']:02d}_{turku['adi'][:30]}.csv",
                        mime="text/csv")

    # ---------------------------------------------------- çeşni kütüphanesi
    with t_cesni:
        st.subheader("Çeşni kütüphanesi — dörtlü ve beşliler")
        st.caption("Her çeşni ızgaradaki perdelerle tanımlı; 27 perdenin her "
                   "biri üzerine aktarılabilir.")
        st.dataframe(pd.DataFrame(nazariye.CESNILER), hide_index=True)

        c1, c2 = st.columns(2)
        with c1:
            cesni_ad = st.selectbox("Çeşni", [c["ad"] for c in nazariye.CESNILER])
        with c2:
            kok = st.selectbox("Kök perde", nazariye.perde_adlari())

        cesni = next(c for c in nazariye.CESNILER if c["ad"] == cesni_ad)
        try:
            st.write(f"**{cesni_ad} / {kok}:** "
                     + " – ".join(nazariye.cesni_uygula(cesni, kok))
                     + f"  \nsapma: {nazariye.cesni_sapma(cesni, kok)} koma")
        except Exception as hata:                         # noqa: BLE001
            st.error(f"Aktarım yapılamadı: {hata}")

        st.markdown("**Aktarım matrisi**")
        matris = []
        for c in nazariye.CESNILER:
            satir = {"Çeşni": c["ad"], "Tip": c["tip"]}
            for p in nazariye.perde_adlari():
                try:
                    satir[p] = "-".join(nazariye.cesni_uygula(c, p))
                except Exception:                         # noqa: BLE001
                    satir[p] = "—"
            matris.append(satir)
        st.dataframe(pd.DataFrame(matris), hide_index=True)

    # -------------------------------------------------------------- yöntem
    with t_yontem:
        st.subheader("Yöntem notları")
        st.markdown(
            "**Tema kodlaması.** Sözler kapalı tema sözlüğüyle kodlanır; her "
            "tema vuruş frekansı ve dizelerle birlikte raporlanır. Gövde "
            "karşılaştırması Türkçe ek alan biçimleri yakalar; yanlış "
            "pozitifler elle denetlenmelidir.\n\n"
            "**Dizi derecesi.** Dizi pesten tize 1'den numaralandırılır; "
            "ortalama, kelimeye denk gelen notaların derece numaraları üzerinden "
            "alınır. İkinci ölçü olarak karar perdesine göre koma değeri "
            "hesaplanır, çünkü makam dizilerinde aralıklar eşit değildir.\n\n"
            "**Çeşni eşleştirmesi.** Her tema için toplanan perdeler, "
            "kütüphanedeki dörtlü ve beşlilerin tüm aktarımlarıyla karşılaştırılır; "
            "*skor* (çeşninin ne kadarı gözlemde var) ve *kapsam* (gözlemin ne "
            "kadarı çeşniyle açıklanıyor) ayrı sütunlarda verilir.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine "
            "dayanır; etiket yoksa sezgisel hizalama deneyseldir ve sonuçlar "
            "yaklaşık sayılmalıdır. Kayıtlar arası diapazon farkı, notaların "
            "diziye hizalanmasıyla kısmen telafi edilir. Perde koma değerleri "
            "doğrulanmadan sayısal sonuç paylaşılmamalıdır.")


if __name__ == "__main__":
    main()