"""
Amasya Türküleri — Tema ve Makam Analiz Uygulaması
==================================================
Çalıştırma:
    pip install -r requirements.txt
    streamlit run app.py

Dosya düzeni (hepsi app.py ile aynı klasörde):
    app.py         bu dosya
    tema.py        tema sözlüğü + söz düzeyi kodlama
    nazariye.py    perde ızgarası, makam dizileri, çeşni kütüphanesi
    musicxml.py    MusicXML ayrıştırma (nota + lyric hizalaması)
    analiz.py      kelime→nota hizalaması, tema ortalamaları, çeşni eşleştirme
    veri.json      48 türkünün sözü, makamı, varsa nota yolu
    nota/*.musicxml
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

# tema.py her temanın "kaynak" alanını taşır (makale için atıf işareti).
# Arayüzde okunabilir karşılığı basılır.
KAYNAK_ADI = {
    "sevgi":          "Eleştirel söylem analizi — tema kodlaması",
    "ayrilik":        "Eleştirel söylem analizi + dize bazlı duygu çıkarımı",
    "olum":           "Eleştirel söylem analizi — tema kodlaması",
    "goc_yol":        "Dize bazlı duygu çıkarımı + duygu sınıflandırma",
    "doga":           "Eleştirel söylem analizi — tema kodlaması",
    "dugun_gelin":    "Eleştirel söylem analizi — tema kodlaması",
    "tasavvuf":       "Eleştirel söylem analizi — tema kodlaması",
    "askerlik_vatan": "Eleştirel söylem analizi — tema kodlaması",
    "mizah_yergi":    "Eleştirel söylem analizi + duygu sınıflandırma",
}


@st.cache_data(show_spinner=False)
def veri_yukle(yol: str, mtime: float) -> dict:
    """mtime önbellek anahtarıdır: veri.json her kaydedildiğinde tazelenir."""
    p = Path(yol)
    if not p.exists():
        return {"turkuler": []}
    return json.loads(p.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def perde_tablosu() -> pd.DataFrame:
    return pd.DataFrame(nazariye.perde_tablosu())


def dizi_al(turku: dict) -> list[str]:
    """Türkünün dizisi: veri.json'da elle verilmişse o, yoksa makam tablosundan."""
    if turku.get("dizi"):
        return list(turku["dizi"])
    return nazariye.dizi(turku["makam"])


def dizi_cercevesi(dizi: list[str]) -> pd.DataFrame:
    """Pesten tize 1, 2, 3 ... numaralandırılmış dizi tablosu."""
    karar = dizi[0]
    satirlar = []
    for i, perde in enumerate(dizi, start=1):
        satirlar.append({
            "Sıra": i,
            "Perde": perde,
            "Karara göre koma": nazariye.koma_farki(karar, perde),
        })
    return pd.DataFrame(satirlar)


def tema_ortalamalari(kelime_df: pd.DataFrame) -> pd.DataFrame:
    """Kelime→nota tablosunu temaya göre kırıp ortalama/SS üretir."""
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


def ortalama_grafigi(g: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=g["tema_ad"], y=g["ort_derece"],
        error_y=dict(type="data", array=g["ss_derece"], visible=True),
        marker_color="#4c72b0",
    ))
    fig.update_layout(
        height=420, margin=dict(l=10, r=10, t=50, b=10), showlegend=False,
        yaxis_title="Ortalama dizi derecesi (pesten tize)",
        title="Tema bazlı nota ortalamaları (hata çubuğu = standart sapma)",
    )
    return fig


def koma_grafigi(g: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=g["tema_ad"], y=g["ort_koma"],
        error_y=dict(type="data", array=g["ss_koma"], visible=True),
        marker_color="#dd8452",
    ))
    fig.update_layout(
        height=420, margin=dict(l=10, r=10, t=50, b=10), showlegend=False,
        yaxis_title="Karardan uzaklık (koma)",
        title="Tema bazlı koma ortalamaları",
    )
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
    return pd.DataFrame(esles).sort_values("skor", ascending=False).head(10)


def kaynak_uyari():
    if getattr(nazariye, "DOGRULANDI", True) is False:
        st.warning(
            "Perde ızgarası ve çeşni kütüphanesi **doğrulanmadı** "
            "(`nazariye.DOGRULANDI = False`). Koma değerlerini tez kaynağınla "
            "karşılaştırmadan makaleye sayı olarak aktarma."
        )


# --------------------------------------------------------------------- giriş

def main():
    mtime = VERI_YOLU.stat().st_mtime if VERI_YOLU.exists() else 0.0
    veri = veri_yukle(str(VERI_YOLU), mtime)
    turkuler = veri.get("turkuler", [])

    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    # veri.json yoksa/bozuksa arayüzden yükleme şansı ver
    if not turkuler:
        st.error("`veri.json` bulunamadı ya da boş. Dosyayı `app.py` ile aynı "
                 "klasöre koy ya da aşağıdan yükle.")
        yuklenen = st.file_uploader("veri.json yükle", type=["json"])
        if yuklenen is not None:
            try:
                veri = json.loads(yuklenen.getvalue().decode("utf-8-sig"))
                turkuler = veri.get("turkuler", [])
            except json.JSONDecodeError as hata:
                st.error(f"JSON okunamadı — satır {hata.lineno}: {hata.msg}")
        if not turkuler:
            st.stop()

    kaynak_uyari()

    # ------------------------------------------------------- kenar çubuğu
    adlar = [f"{t['id']:02d} · {t['adi']} ({t.get('makam', '—')})" for t in turkuler]
    secim = st.sidebar.selectbox("Türkü seç", adlar)
    turku = turkuler[adlar.index(secim)]

    st.sidebar.markdown(
        f"**Makam:** {turku.get('makam', '—')}  \n"
        f"**Karar:** {turku.get('karar') or turku.get('makam', '—')}  \n"
        f"**Dize:** {len(tema.satirlar(turku.get('sozler', '')))}"
    )
    if turku.get("ikincil_makam"):
        st.sidebar.markdown(f"**İkincil makam:** {turku['ikincil_makam']}")
    st.sidebar.divider()
    st.sidebar.caption(
        "Nota analizi için ilgili sekmeden MusicXML yükle. "
        "Söz–nota hizalaması `<lyric><text>` etiketlerine dayanır."
    )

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

    try:
        dizi = dizi_al(turku)
    except KeyError:
        st.error(f"`{turku.get('makam')}` makamı `nazariye.MAKAMLAR` içinde tanımlı değil.")
        st.stop()

    soz_tema = tema.soz_temalari(turku.get("sozler", ""))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Makam", turku.get("makam", "—"))
    c2.metric("Dizi perdesi", len(dizi))
    c3.metric("Tespit edilen tema", len(soz_tema))
    c4.metric("Tema vuruşu", sum(sum(v["kelimeler"].values()) for v in soz_tema.values()))

    sekme_dizi, sekme_soz, sekme_nota, sekme_cesni, sekme_yontem = st.tabs(
        ["Makam dizisi", "Tema analizi (söz)", "Nota analizi (MusicXML)",
         "Çeşni kütüphanesi", "Yöntem"]
    )

    # ------------------------------------------------------- 1. makam dizisi
    with sekme_dizi:
        st.subheader(f"{turku.get('makam', '—')} dizisi — pesten tize")
        st.dataframe(dizi_cercevesi(dizi), hide_index=True, use_container_width=True)

        st.markdown("**Diziyi oluşturan çeşniler**")
        dilimler = analiz.cesni_esles(dizi)
        if dilimler:
            st.dataframe(pd.DataFrame(dilimler), hide_index=True,
                         use_container_width=True)
        else:
            st.info("Bu dizi için çeşni eşleşmesi bulunamadı; "
                    "`nazariye.CESNILER` tablosunu kontrol et.")

        with st.expander("AEU perde ızgarası"):
            st.caption("Perde adı, koma karşılığı ve dizi derecesi eşlemesi.")
            st.dataframe(perde_tablosu(), hide_index=True, use_container_width=True)

    # ---------------------------------------------------------- 2. söz teması
    with sekme_soz:
        st.subheader("Söz düzeyi tema kodlaması")
        if not soz_tema:
            st.info("Bu türküde sözlükteki temalara denk gelen kelime bulunamadı.")
        for tk, v in sorted(soz_tema.items(),
                            key=lambda x: -sum(x[1]["kelimeler"].values())):
            vurus = sum(v["kelimeler"].values())
            with st.expander(f"{v['tema']} — {vurus} vuruş, {len(v['dizeler'])} dize"):
                st.write("**Anahtar kelimeler:** " +
                         ", ".join(f"{k} ({n})" for k, n in
                                   sorted(v["kelimeler"].items(), key=lambda x: -x[1])))
                st.caption("Kuramsal dayanak: " + KAYNAK_ADI.get(tk, "—"))
                st.write("**Dizeler**")
                for d in v["dizeler"][:8]:
                    st.write("· " + d)

        if soz_tema:
            st.markdown("### Tema vuruş frekansları")
            ozet = pd.DataFrame([
                {"Tema": v["tema"],
                 "Vuruş": sum(v["kelimeler"].values()),
                 "Farklı kelime": len(v["kelimeler"]),
                 "Dize": len(v["dizeler"])}
                for v in soz_tema.values()
            ]).sort_values("Vuruş", ascending=False)
            st.dataframe(ozet, hide_index=True, use_container_width=True)

    # --------------------------------------------------------- 3. nota analizi
    with sekme_nota:
        st.subheader("MusicXML nota analizi")
        st.caption("Herhangi bir türkünün nota dosyasını yükle; analiz o dosya "
                   "üzerinden yürür.")

        varsayilan = turku.get("musicxml")
        if varsayilan and (BURASI / varsayilan).exists():
            st.success(f"Kayıtlı nota bulundu: `{varsayilan}`")

        yuklenen = st.file_uploader("MusicXML / XML yükle",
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
            except Exception as hata:                      # noqa: BLE001
                st.error(f"Dosya ayrıştırılamadı: {hata}")
                st.stop()

            toplam = len(nota["notes"])
            st.write(f"**{toplam} nota** ayrıştırıldı. "
                     f"Lyric etiketi: {'var' if nota.get('has_lyrics') else 'yok'}")
            if not nota.get("has_lyrics") and yontem == "lyric":
                st.warning("Dosyada `<lyric>` etiketi yok. Hizalama yapılamaz; "
                           "yukarıdaki kutuyu işaretleyerek sezgisel hizalamayı "
                           "dene ya da sonuçları 'yaklaşık' olarak işaretle.")

            try:
                kelime_df = analiz.nota_tablosu(nota, dizi, yontem=yontem)
            except Exception as hata:                      # noqa: BLE001
                st.error(f"Analiz çalışmadı: {hata}")
                st.stop()

            if kelime_df is None or kelime_df.empty:
                st.info("Hizalanmış kelime–nota çifti üretilemedi.")
            else:
                st.markdown("**Kelime → nota hizalaması (ilk 30 satır)**")
                st.dataframe(kelime_df.head(30), hide_index=True,
                             use_container_width=True)

                g = tema_ortalamalari(kelime_df)
                if g.empty:
                    st.info("Nota hizalaması ile tema sözlüğü kesişmedi.")
                else:
                    st.markdown("### Tema bazlı nota ortalamaları")
                    st.dataframe(
                        g[["tema_ad", "n", "ort_derece", "ss_derece",
                           "ort_koma", "ss_koma"]]
                        .rename(columns={"tema_ad": "Tema",
                                         "n": "Nota sayısı",
                                         "ort_derece": "Ort. dizi derecesi",
                                         "ss_derece": "SS (derece)",
                                         "ort_koma": "Ort. koma",
                                         "ss_koma": "SS (koma)"}),
                        hide_index=True, use_container_width=True)

                    st.plotly_chart(ortalama_grafigi(g), use_container_width=True)
                    st.plotly_chart(koma_grafigi(g), use_container_width=True)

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
                        st.plotly_chart(fig, use_container_width=True)

                    st.markdown("### Tema → makamsal dörtlü / beşli eşleşmesi")
                    for tk, v in sorted(soz_tema.items(),
                                        key=lambda x: -sum(x[1]["kelimeler"].values())):
                        with st.expander(tema.TEMALAR[tk]["ad"]):
                            alt_g = g[g["tema"] == tk]
                            if not alt_g.empty:
                                satir = alt_g.iloc[0]
                                st.write(
                                    f"**Ortalama:** {satir['ort_derece']:.2f}. derece "
                                    f"(SS {satir['ss_derece']:.2f}) · "
                                    f"{satir['ort_koma']:.1f} koma "
                                    f"(SS {satir['ss_koma']:.1f}) · "
                                    f"n = {int(satir['n'])}"
                                )
                            cdf = tema_cesni_tablosu(kelime_df, tk)
                            if cdf.empty:
                                st.caption("Bu tema için çeşni eşleşmesi yok.")
                            else:
                                st.dataframe(cdf, hide_index=True,
                                             use_container_width=True)

                    st.download_button(
                        "Analiz tablosunu CSV indir",
                        kelime_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"{turku['id']:02d}_{turku['adi'][:30]}.csv",
                        mime="text/csv",
                    )

    # ---------------------------------------------------- 4. çeşni kütüphanesi
    with sekme_cesni:
        st.subheader("Çeşni kütüphanesi — dörtlü ve beşli yapıları")
        st.caption("Her çeşni, 24 perdenin her biri üzerine aktarılabilir; "
                   "kütüphane sabit bir kök perdeye bağlı değil.")

        cesni_df = pd.DataFrame(nazariye.CESNILER)
        st.dataframe(cesni_df, hide_index=True, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            cesni_ad = st.selectbox("Çeşni", [c["ad"] for c in nazariye.CESNILER])
        with c2:
            kok = st.selectbox("Kök perde", nazariye.perde_adlari())

        cesni = next(c for c in nazariye.CESNILER if c["ad"] == cesni_ad)
        try:
            perdes = nazariye.cesni_uygula(cesni, kok)
            st.write(f"**{cesni_ad} / {kok}:** " + " – ".join(perdes))
        except Exception as hata:                          # noqa: BLE001
            st.error(f"Aktarım yapılamadı: {hata}")

        st.markdown("**Tüm kök perdeler üzerinde aktarım matrisi**")
        matris = []
        for c in nazariye.CESNILER:
            satir = {"Çeşni": c["ad"], "Tip": c["tip"]}
            for p in nazariye.perde_adlari():
                try:
                    satir[p] = "-".join(nazariye.cesni_uygula(c, p))
                except Exception:                          # noqa: BLE001
                    satir[p] = "—"
            matris.append(satir)
        st.dataframe(pd.DataFrame(matris), hide_index=True, use_container_width=True)

    # -------------------------------------------------------------- 5. yöntem
    with sekme_yontem:
        st.subheader("Yöntem notları")
        st.markdown(
            "**Tema kodlaması.** Sözler kapalı tema sözlüğüyle kodlanır; her tema "
            "frekans ve dizelerle birlikte raporlanır. Gövde karşılaştırması "
            "(`kok_eslesme`) Türkçe ek alan biçimleri yakalar; yanlış pozitifler "
            "elle denetlenmelidir.\n\n"
            "**Dizi derecesi.** Dizi pesten tize 1'den başlayarak numaralandırılır; "
            "ortalama, kelimeye denk gelen notaların derece numaraları üzerinden "
            "alınır. İkinci ölçü olarak karar perdesine göre koma değeri hesaplanır, "
            "çünkü makam dizilerinde aralıklar eşit değildir.\n\n"
            "**Çeşni eşleştirmesi.** Her tema için toplanan perdeler, kütüphanedeki "
            "dörtlü ve beşlilerin tüm aktarımlarıyla karşılaştırılır; en yüksek "
            "örtüşme skoru raporlanır.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine "
            "dayanır; etiket yoksa sezgisel hizalama deneyseldir ve sonuçlar "
            "yaklaşık sayılmalıdır. Perde koma değerleri doğrulanmadan sayısal "
            "sonuç paylaşılmamalıdır."
        )


if __name__ == "__main__":
    main()