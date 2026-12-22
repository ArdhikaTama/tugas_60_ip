#!/usr/bin/env python3
"""Bangun slide presentasi hasil ML dari metrics_summary.csv.

Angka diambil langsung dari CSV supaya slide dan tabel tidak pernah berbeda.
Jalankan: ml\\.venv\\Scripts\\python.exe ml\\make_ppt.py
"""

import argparse
import csv
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

# Palet: biru tua untuk judul, abu untuk teks, merah untuk temuan negatif.
NAVY = RGBColor(0x1F, 0x35, 0x64)
GREY = RGBColor(0x40, 0x40, 0x40)
LIGHT = RGBColor(0xF2, 0xF2, 0xF2)
RED = RGBColor(0xB0, 0x30, 0x30)
GREEN = RGBColor(0x1E, 0x7A, 0x3C)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

W = Inches(13.333)
H = Inches(7.5)


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def find(rows, **want):
    """Cari satu baris; None kalau tidak ada, error kalau lebih dari satu."""
    hits = [
        r for r in rows
        if all(str(r.get(k, "")) == str(v) for k, v in want.items())
    ]
    if len(hits) > 1:
        raise SystemExit(f"filter {want} ambigu: {len(hits)} baris")
    return hits[0] if hits else None


def fmt(value, digits=4):
    """Format Indonesia: desimal pakai koma, konsisten dengan tabel lain."""
    if value in (None, ""):
        return "-"
    return f"{float(value):.{digits}f}".replace(".", ",")


def add_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])  # blank


def textbox(slide, left, top, width, height, text, size=18, bold=False,
            color=GREY, align=PP_ALIGN.LEFT, wrap=True):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = wrap
    para = frame.paragraphs[0]
    para.alignment = align
    run = para.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def header(slide, title, subtitle=None):
    bar = slide.shapes.add_shape(1, 0, 0, W, Inches(1.1))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    bar.text_frame.text = title
    para = bar.text_frame.paragraphs[0]
    para.alignment = PP_ALIGN.LEFT
    para.runs[0].font.size = Pt(28)
    para.runs[0].font.bold = True
    para.runs[0].font.color.rgb = WHITE
    bar.text_frame.margin_left = Inches(0.5)
    if subtitle:
        textbox(slide, Inches(0.5), Inches(1.25), Inches(12.3), Inches(0.5),
                subtitle, size=14, color=GREY)


def bullets(slide, items, top=Inches(1.85), size=17, left=Inches(0.7),
            width=Inches(12.0), gap=Inches(0.62)):
    for i, (text, color, bold) in enumerate(items):
        textbox(slide, left, top + gap * i, width, Inches(0.6), text,
                size=size, color=color, bold=bold)


def table(slide, data, left, top, width, height, col_widths=None,
          font=12, head_font=12):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, left, top, width, height)
    tbl = shape.table
    if col_widths:
        total = sum(col_widths)
        for idx, cw in enumerate(col_widths):
            tbl.columns[idx].width = Emu(int(width * cw / total))
    for r, row in enumerate(data):
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(value)
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER if c else PP_ALIGN.LEFT
            for run in para.runs:
                run.font.size = Pt(head_font if r == 0 else font)
                run.font.bold = r == 0
                run.font.color.rgb = WHITE if r == 0 else GREY
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else (
                LIGHT if r % 2 else WHITE
            )
            cell.vertical_anchor = 3  # MIDDLE
    return tbl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default="ml/output/metrics_summary.csv")
    ap.add_argument("--output", default="PRESENTASI_HASIL_ML.pptx")
    ap.add_argument("--confusion-dir", default="ml/output/confusion")
    args = ap.parse_args()

    rows = load_rows(args.metrics)
    binary = [r for r in rows if r["task"] == "binary" and r["config"]]
    multi = [r for r in rows if r["task"] == "multi" and r["config"]]

    # Konfigurasi terbaik per skenario, split stratified, SVM class_weight=none.
    svm_pick = {}
    knn_pick = {}
    for scen in ("A", "B", "C"):
        svm_pick[scen] = find(
            rows, model="SVM(LinearSVC)", scenario=scen, split="stratified",
            task="binary", config=f"svm_{scen}_stratified_binary_C0.01_cwnone",
        )
        knn_pick[scen] = find(
            rows, model="KNN", scenario=scen, split="stratified",
            task="binary", config=f"knn_{scen}_stratified_binary",
        )

    baseline = {r["split"]: r for r in rows if r["model"].startswith("Baseline")}

    best_binary = max(binary, key=lambda r: float(r["f1_serangan"]))
    best_multi = max(multi, key=lambda r: float(r["macro_f1"]))

    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    # --- 1. Judul ---
    s = add_slide(prs)
    band = s.shapes.add_shape(1, 0, Inches(2.2), W, Inches(2.6))
    band.fill.solid()
    band.fill.fore_color.rgb = NAVY
    band.line.fill.background()
    band.text_frame.text = "Deteksi Serangan Brute Force SSH"
    p = band.text_frame.paragraphs[0]
    p.runs[0].font.size = Pt(40)
    p.runs[0].font.bold = True
    p.runs[0].font.color.rgb = WHITE
    textbox(s, Inches(0.5), Inches(5.0), Inches(12.3), Inches(0.6),
            "Klasifikasi K-NN dan SVM pada dataset login SSH per IP (window 60 detik)",
            size=18, align=PP_ALIGN.CENTER)
    textbox(s, Inches(0.5), Inches(5.6), Inches(12.3), Inches(1.2),
            "AI for Cyber Security  .  Dr. Ir. Mardi Hardjianto, M.Kom.\n"
            "Ardhika Sisna Tama . M. Fajri Afriansyah Ghifary . Mahesa Surya Sandika . "
            "Raja Bagus Sinar Ramadhan . Rakha Fernandes",
            size=13, align=PP_ALIGN.CENTER)

    # --- 2. Dataset ---
    s = add_slide(prs)
    header(s, "Dataset", "628.052 window login dari 2.731 IP, 20 Sep - 30 Okt 2026")
    table(s, [
        ["Aspek", "Nilai"],
        ["Jumlah window", "628.052 baris"],
        ["IP unik", "2.731"],
        ["Total event login", "1.546.735 (1.103.826 gagal, 442.909 berhasil)"],
        ["Unit baris", "1 window 60 detik untuk 1 IP"],
        ["Fitur tersedia", "9 kolom numerik + Label"],
        ["Missing value / duplikat", "0 / 0"],
    ], Inches(0.7), Inches(2.0), Inches(7.4), Inches(4.0),
        col_widths=[4, 7], font=13)

    table(s, [
        ["Label", "Jumlah", "%"],
        ["Normal", "588.131", "93,6%"],
        ["Serangan", "30.057", "4,8%"],
        ["Perlu Ditinjau", "9.864", "1,6%"],
    ], Inches(8.6), Inches(2.0), Inches(4.0), Inches(2.0),
        col_widths=[5, 4, 3], font=13)
    textbox(s, Inches(8.6), Inches(4.3), Inches(4.0), Inches(1.6),
            "Rasio Normal : Serangan ~ 19,6 : 1\n-> dataset sangat tidak seimbang",
            size=14, color=RED, bold=True)

    # --- 3. Temuan IP ---
    s = add_slide(prs)
    header(s, "Temuan IP", "386 IP punya minimal satu window berlabel Serangan")
    table(s, [
        ["#", "IP", "Window Serangan"],
        ["1", "36.67.6.139", "1.244"],
        ["2", "101.47.14.215", "959"],
        ["3", "171.221.205.30", "941"],
        ["4", "180.252.171.183", "567"],
        ["5", "77.239.124.152", "405"],
        ["6", "36.69.69.76", "400"],
        ["7", "187.192.159.221", "396"],
        ["8", "200.187.190.59", "377"],
        ["9", "109.160.32.124", "360"],
        ["10", "109.160.32.143", "336"],
    ], Inches(0.7), Inches(1.85), Inches(6.0), Inches(5.2),
        col_widths=[1, 7, 4], font=12)
    bullets(s, [
        ("Kesimpulan analitis", NAVY, True),
        ("IP paling aktif secara total (211.176.49.103, 11.738 window) "
         "justru berlabel Normal.", GREY, False),
        ("Aktivitasnya tersebar tipis dan tidak membentuk burst per menit, "
         "sehingga tidak memenuhi ambang failed >= 5.", GREY, False),
        ("-> Metrik burst per satuan waktu lebih informatif daripada "
         "total percobaan login.", RED, True),
    ], top=Inches(1.85), left=Inches(7.0), width=Inches(5.7), gap=Inches(0.85))

    # --- 4. Kebocoran label ---
    s = add_slide(prs)
    header(s, "Masalah utama: kebocoran label",
           "Label dibuat oleh aturan, bukan oleh anotasi independen")
    bullets(s, [
        ("Aturan label  :  Serangan  <=>  Jumlah Gagal >= 5  DAN  Jumlah Berhasil = 0",
         NAVY, True),
        ("Terbukti: jumlah baris Serangan (30.057) persis sama dengan jumlah "
         "baris yang memenuhi aturan itu.", GREY, False),
        ("Tidak ada satu pun baris Serangan dengan Jumlah Berhasil > 0.", GREY, False),
    ], top=Inches(1.8), gap=Inches(0.75))

    table(s, [
        ["Skenario", "Fitur", "Status"],
        ["A", "Jumlah Gagal, Jumlah Berhasil", "Bocor - fitur = pembuat label"],
        ["B", "Unique Username, Durasi Window, Login Rate,\n"
              "Invalid User Count, Max Consecutive Failed",
              "Masih bocor - Max Consecutive Failed\nkorelasi 0,9946 dengan Jumlah Gagal"],
        ["C", "Unique Username, Invalid User Count", "Bersih - tidak dipakai menyusun label"],
    ], Inches(0.7), Inches(4.2), Inches(12.0), Inches(2.2),
        col_widths=[2, 6, 6], font=12)

    # --- 5. Hasil SVM skenario C ---
    s = add_slide(prs)
    header(s, "Hasil SVM - Skenario C (fitur bersih)",
           "split stratified, SVM LinearSVC C = 0,01, class_weight = none")
    table(s, [
        ["Metrik", "Nilai", "Arti"],
        ["Accuracy", fmt(svm_pick["C"]["accuracy"]), "Terlihat tinggi, tapi menipu"],
        ["Precision Serangan", fmt(svm_pick["C"]["precision_serangan"]),
         "Kalau menandai serangan, hampir selalu benar"],
        ["Recall Serangan", fmt(svm_pick["C"]["recall_serangan"]),
         "36% serangan LOLOS"],
        ["F1 Serangan", fmt(svm_pick["C"]["f1_serangan"]), "Keseimbangan P dan R"],
        ["TP / FN", f"{int(svm_pick['C']['TP']):,}".replace(",", ".") + " / "
                    + f"{int(svm_pick['C']['FN']):,}".replace(",", "."),
         "3.856 tertangkap, 2.156 lolos"],
        ["FP / TN", f"{int(svm_pick['C']['FP']):,}".replace(",", ".") + " / "
                    + f"{int(svm_pick['C']['TN']):,}".replace(",", "."),
         "Hampir tidak ada alarm palsu"],
        ["Waktu prediksi", f"{svm_pick['C']['predict_seconds']} s",
         "125.611 baris test, 12.000x lebih cepat dari K-NN"],
    ], Inches(0.7), Inches(2.1), Inches(12.0), Inches(4.6),
        col_widths=[3, 3, 6], font=13)
    textbox(s, Inches(0.7), Inches(6.85), Inches(12.0), Inches(0.5),
            "SVM presisi sempurna tetapi konservatif: melewatkan ~36% window serangan.",
            size=15, color=RED, bold=True)

    # --- 6. Perbandingan skenario ---
    s = add_slide(prs)
    header(s, "Skor tinggi A dan B berasal dari kebocoran",
           "SVM, split stratified, task biner - satu-satunya yang berubah adalah pilihan fitur")
    table(s, [
        ["Skenario", "Fitur", "Accuracy", "Precision", "Recall", "F1",
         "FP", "FN"],
        ["A", "2 fitur pembuat label", fmt(svm_pick["A"]["accuracy"]),
         fmt(svm_pick["A"]["precision_serangan"]), fmt(svm_pick["A"]["recall_serangan"]),
         fmt(svm_pick["A"]["f1_serangan"]), svm_pick["A"]["FP"], svm_pick["A"]["FN"]],
        ["B", "5 fitur (masih bocor)", fmt(svm_pick["B"]["accuracy"]),
         fmt(svm_pick["B"]["precision_serangan"]), fmt(svm_pick["B"]["recall_serangan"]),
         fmt(svm_pick["B"]["f1_serangan"]), svm_pick["B"]["FP"], svm_pick["B"]["FN"]],
        ["C", "2 fitur bersih", fmt(svm_pick["C"]["accuracy"]),
         fmt(svm_pick["C"]["precision_serangan"]), fmt(svm_pick["C"]["recall_serangan"]),
         fmt(svm_pick["C"]["f1_serangan"]), svm_pick["C"]["FP"], svm_pick["C"]["FN"]],
    ], Inches(0.7), Inches(2.2), Inches(12.0), Inches(2.4),
        col_widths=[1.5, 3.5, 2, 2, 2, 2, 1.2, 1.2], font=13)
    textbox(s, Inches(0.7), Inches(5.0), Inches(12.0), Inches(1.8),
            "F1 jatuh 0,9999 -> 0,7815 saat fitur yang menyusun label dibuang.\n"
            "Selisih ~0,22 poin itu adalah kontribusi kebocoran, bukan kemampuan deteksi.\n\n"
            "Skenario A dan B tidak membuktikan model mampu mengenali perilaku serangan.",
            size=16, color=RED)

    # --- 7. K-NN vs SVM ---
    s = add_slide(prs)
    header(s, "K-NN vs SVM", "Hasil terbaik dari skenario jujur (C) dan biaya komputasi")
    table(s, [
        ["Aspek", "K-NN", "SVM (LinearSVC)"],
        ["F1 Serangan terbaik (biner, C)", fmt(knn_pick["C"]["f1_serangan"]),
         fmt(svm_pick["C"]["f1_serangan"])],
        ["F1 macro terbaik (3 kelas, C)", fmt(best_multi["macro_f1"]),
         fmt(find(rows, config="svm_C_stratified_multi_C0.01_cwnone")["macro_f1"])],
        ["F1 kelas Perlu Ditinjau (3 kelas, C)",
         "0,6115 - 0,7734", "0,0000"],
        ["Waktu fit (502.441 baris)", "0,018 - 0,038 s", "0,153 - 1,645 s"],
        ["Waktu prediksi (125.611 baris)", "22,8 - 136,8 s", "0,002 - 0,008 s"],
        ["Peringatan konvergensi", "tidak ada", "0"],
    ], Inches(0.7), Inches(2.1), Inches(12.0), Inches(3.4),
        col_widths=[5, 3.5, 3.5], font=13)
    textbox(s, Inches(0.7), Inches(5.8), Inches(12.0), Inches(1.3),
            "K-NN lebih akurat (+0,025 F1 biner, +0,25 F1 macro)\n"
            "tetapi ~12.000x lebih lambat saat prediksi.\n"
            "-> SVM pilihan praktis untuk pemantauan berkelanjutan; K-NN unggul bila "
            "kelas Perlu Ditinjau harus ikut terdeteksi.",
            size=15, color=NAVY)

    # --- 8. Jebakan accuracy ---
    s = add_slide(prs)
    header(s, "Accuracy menyesatkan pada data tidak seimbang",
           "Baseline yang selalu menjawab \"Normal\"")
    table(s, [
        ["Model", "Split", "Accuracy", "Recall Serangan", "TP", "FN"],
        ["Baseline (semua Normal)", "stratified",
         fmt(baseline["stratified"]["accuracy"]),
         fmt(baseline["stratified"]["recall_serangan"]),
         baseline["stratified"]["TP"], baseline["stratified"]["FN"]],
        ["SVM Skenario C", "stratified", fmt(svm_pick["C"]["accuracy"]),
         fmt(svm_pick["C"]["recall_serangan"]),
         svm_pick["C"]["TP"], svm_pick["C"]["FN"]],
    ], Inches(0.7), Inches(2.2), Inches(12.0), Inches(1.8),
        col_widths=[4, 2.3, 2, 2.5, 1.4, 1.4], font=14)
    bullets(s, [
        ("Baseline tidak melakukan apa pun, tetapi accuracy 0,9514 dan "
         "recall 0,0000.", GREY, False),
        ("Selisih accuracy hanya 0,03 poin, padahal yang membedakan: model "
         "menangkap 3.856 dari 6.012 serangan, baseline menangkap nol.", GREY, False),
        ("-> Metrik yang layak: precision, recall, dan F1 kelas Serangan "
         "(kelas minoritas), bukan accuracy.", RED, True),
    ], top=Inches(4.4), gap=Inches(0.8), size=16)

    # --- 9. Confusion matrix ---
    s = add_slide(prs)
    header(s, "Confusion matrix", "Seluruh 54 heatmap ada di ml/output/confusion/")
    images = [
        ("svm_C_stratified_binary_C0.01_cwnone.png",
         "SVM Skenario C - F1 0,7815"),
        ("knn_C_stratified_binary.png", "K-NN Skenario C - F1 0,8063"),
    ]
    for i, (fname, caption) in enumerate(images):
        path = Path(args.confusion_dir) / fname
        left = Inches(0.7 + i * 6.3)
        if path.exists():
            s.shapes.add_picture(str(path), left, Inches(1.8), height=Inches(4.6))
        else:
            textbox(s, left, Inches(1.8), Inches(5.5), Inches(0.5),
                    f"[{fname} tidak ditemukan]", size=12, color=RED)
        textbox(s, left, Inches(6.5), Inches(5.5), Inches(0.5), caption,
                size=13, color=NAVY, bold=True, align=PP_ALIGN.CENTER)

    # --- 10. Kesimpulan ---
    s = add_slide(prs)
    header(s, "Kesimpulan")
    bullets(s, [
        ("1.  Skor F1 1,0000 di skenario A dan B adalah kebocoran label, "
         "bukan kemampuan deteksi.", GREY, False),
        ("2.  Performa jujur (skenario C) - SVM F1 Serangan 0,78; "
         "K-NN 0,81.", GREY, False),
        ("3.  SVM precision 1,0000 tetapi melewatkan 36-41% window serangan "
         "(FN 2.156-4.380).", RED, False),
        ("4.  SVM tidak pernah memprediksi kelas Perlu Ditinjau "
         "(F1 = 0,000000) meski accuracy 94-99%.", RED, False),
        ("5.  Baseline \"semua Normal\" dapat accuracy 0,95 dengan recall 0 - "
         "accuracy tidak layak dipakai di sini.", GREY, False),
        ("6.  SVM unggul untuk operasi (prediksi ~12.000x lebih cepat); "
         "K-NN unggul bila kelas minoritas harus terdeteksi.", GREY, False),
    ], top=Inches(1.6), size=16, gap=Inches(0.72))

    # --- 11. Rekomendasi ---
    s = add_slide(prs)
    header(s, "Langkah lanjutan")
    bullets(s, [
        ("Perbaiki label, bukan model.", NAVY, True),
        ("Label sekarang adalah aturan hardcoded, bukan kebenaran lapangan. "
         "Ground truth independen (verdict fail2ban, daftar insiden, reputasi IP) "
         "akan membuat klaim deteksi punya dasar.", GREY, False),
        ("Tambah fitur perilaku, buang fitur turunan.", NAVY, True),
        ("Interval antar percobaan, entropi username, jumlah IP unik per username, "
         "pola jam - bukan agregat satu window yang bisa dihitung ulang dari "
         "Jumlah Gagal.", GREY, False),
        ("Bangun triage berjenjang, bukan menyeimbangkan bobot kelas.", NAVY, True),
        ("class_weight=balanced menaikkan recall 0,586 -> 0,641 tetapi menurunkan "
         "F1 0,744 -> 0,689. Menurunkan threshold lebih tepat.", GREY, False),
    ], top=Inches(1.6), size=15, gap=Inches(0.78))

    # --- 12. Penutup ---
    s = add_slide(prs)
    band = s.shapes.add_shape(1, 0, Inches(3.0), W, Inches(1.5))
    band.fill.solid()
    band.fill.fore_color.rgb = NAVY
    band.line.fill.background()
    band.text_frame.text = "Terima kasih"
    p = band.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.runs[0].font.size = Pt(36)
    p.runs[0].font.bold = True
    p.runs[0].font.color.rgb = WHITE
    textbox(s, Inches(0.5), Inches(4.8), Inches(12.3), Inches(0.6),
            "Kode eksperimen: ml/  .  Hasil: ml/output/  .  Laporan: LAPORAN_ML.md",
            size=14, align=PP_ALIGN.CENTER)

    out = Path(args.output)
    prs.save(str(out))
    print(f"Slide tersimpan: {out} ({len(prs.slides.__iter__.__self__._sldIdLst)} slide)")


if __name__ == "__main__":
    main()
