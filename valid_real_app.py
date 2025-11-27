# streamlit_validitas_reliabilitas.py
import streamlit as st
import pandas as pd
import numpy as np
from scipy import stats
import io

st.set_page_config(page_title="Validitas & Reliabilitas", layout="wide")

def cronbach_alpha(df):
    # df: items as columns, respondents as rows
    df = df.dropna(axis=0, how='any')
    k = df.shape[1]
    if k <= 1:
        return np.nan
    item_vars = df.var(axis=0, ddof=1)
    total_var = df.sum(axis=1).var(ddof=1)
    alpha = (k / (k - 1)) * (1 - item_vars.sum() / total_var)
    return alpha

def item_total_correlation(df):
    # compute item-total correlation excluding the item itself
    results = []
    df_clean = df.dropna(axis=0, how='any')
    for col in df_clean.columns:
        item = df_clean[col]
        total_excl = df_clean.drop(columns=[col]).sum(axis=1)
        if total_excl.std(ddof=1) == 0 or item.std(ddof=1) == 0:
            r, p = np.nan, np.nan
        else:
            r, p = stats.pearsonr(item, total_excl)
        results.append({
            "item": col,
            "mean": item.mean(),
            "std": item.std(ddof=1),
            "item_total_r": r,
            "p_value": p
        })
    return pd.DataFrame(results)

def alpha_if_item_deleted(df):
    alphas = []
    for col in df.columns:
        df_drop = df.drop(columns=[col])
        alphas.append({"item": col, "alpha_if_deleted": cronbach_alpha(df_drop)})
    return pd.DataFrame(alphas)

st.title("Hitung Validitas & Reliabilitas")
st.write("Upload file CSV. Baris = responden. Kolom = item/pertanyaan. Nilai numerik.")

uploaded = st.file_uploader("Pilih file CSV", type=["csv"])
if uploaded is None:
    st.write("Contoh format CSV:")
    st.write("item1,item2,item3")
    st.write("4,3,5")
    st.write("2,2,3")
    st.write("")
    st.info("Atau seret file Anda ke sini.")
else:
    try:
        df = pd.read_csv(uploaded)
    except Exception as e:
        st.error(f"Gagal membaca CSV: {e}")
        st.stop()

    # Pilih kolom numeric saja
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if len(numeric_cols) == 0:
        st.error("Tidak ada kolom numerik. Pastikan jawaban berupa angka.")
        st.stop()

    st.sidebar.header("Pengaturan")
    cols_to_use = st.sidebar.multiselect("Pilih kolom item", numeric_cols, default=numeric_cols)
    df_items = df[cols_to_use].copy()

    st.subheader("Preview data")
    st.dataframe(df_items.head(50))

    st.subheader("Reliabilitas (Cronbach's Alpha)")
    alpha = cronbach_alpha(df_items)
    st.metric("Cronbach's alpha", f"{alpha:.4f}" if not np.isnan(alpha) else "NaN")

    st.subheader("Validitas Item (Item-Total Correlation)")
    itc = item_total_correlation(df_items)
    # flag r < 0.30 sebagai lemah
    itc["flag_lemah"] = itc["item_total_r"].apply(lambda x: "LEMAH" if pd.notna(x) and abs(x) < 0.30 else "")
    st.dataframe(itc.style.format({"mean":"{:.3f}", "std":"{:.3f}", "item_total_r":"{:.3f}", "p_value":"{:.4f}"}))

    st.subheader("Cronbach's Alpha jika Item Dihapus")
    alpha_del = alpha_if_item_deleted(df_items)
    st.dataframe(alpha_del.style.format({"alpha_if_deleted":"{:.4f}"}))

    # Ringkasan rekomendasi sederhana
    st.subheader("Rekomendasi singkat")
    recs = []
    if alpha >= 0.7:
        recs.append("Reliabilitas baik.")
    elif alpha >= 0.6:
        recs.append("Reliabilitas cukup. Pertimbangkan revisi item lemah.")
    else:
        recs.append("Reliabilitas rendah. Periksa item bermasalah atau jumlah item.")

    weak_items = itc[itc["flag_lemah"] == "LEMAH"]["item"].tolist()
    if len(weak_items) > 0:
        recs.append("Item dengan korelasi lemah: " + ", ".join(map(str, weak_items)))
    else:
        recs.append("Tidak ditemukan item dengan korelasi lemah (r < 0.30).")

    for r in recs:
        st.write(r)

    # Download results
    out_buf = io.BytesIO()
    with pd.ExcelWriter(out_buf, engine="xlsxwriter") as writer:
        df_items.to_excel(writer, sheet_name="data_raw", index=False)
        itc.to_excel(writer, sheet_name="item_total_corr", index=False)
        alpha_del.to_excel(writer, sheet_name="alpha_if_deleted", index=False)
        summary = pd.DataFrame([{"cronbach_alpha": alpha}])
        summary.to_excel(writer, sheet_name="summary", index=False)
        writer.save()
        out_buf.seek(0)

    st.download_button("Download hasil (Excel)", data=out_buf, file_name="hasil_validitas_reliabilitas.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
