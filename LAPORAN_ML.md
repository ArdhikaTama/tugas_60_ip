# Laporan ML: Klasifikasi K-NN dan SVM pada Dataset Login SSH

Tugas mata kuliah **AI for Cyber Security** (Dr. Ir. Mardi Hardjianto, M.Kom.).
Dataset berasal dari pipeline `tugas_60_ip` (lihat `laporan.md`) dan seluruh kode eksperimen ada di folder `ml/`.

---

## 1. Tujuan

Tujuan tugas ini ada empat:

1. Membangun klasifikasi **K-NN** dan **SVM** di atas dataset aktivitas login SSH per IP per menit.
2. Mengevaluasi kedua model dengan confusion matrix serta accuracy, precision, recall, dan F1-score.
3. Membandingkan performa K-NN dan SVM, termasuk pengaruh pemilihan fitur.
4. Menunjukkan dampak **dataset tidak seimbang (imbalanced)** terhadap pemilihan metrik evaluasi.

Dua skenario klasifikasi dikerjakan:

- **Utama (biner):** Normal vs Serangan, dengan Serangan sebagai kelas positif.
- **Tambahan (3 kelas):** Normal, Serangan, Perlu Ditinjau, dievaluasi dengan skema One-vs-Rest.

---

## 2. Dataset

### 2.1 Sumber dan bentuk

| Aspek | Nilai |
|---|---|
| File | `hasil_auth_per_ip_60_detik/Auth_Per_IP_60_Detik.csv` |
| Ukuran file | 55,6 MB |
| Jumlah baris | 628.052 |
| Jumlah kolom | 13 |
| IP unik | 2.731 |
| Rentang waktu | 2026-09-20 06:00:00 s.d. 2026-10-30 22:59:00 |
| Missing value | 0 di semua kolom |
| Duplikat (IP + Interval Mulai) | 0 |
| Unit baris | satu window 60 detik untuk satu IP |

Kolom dataset:

```
IP Address, Interval Mulai, Interval Selesai, Total Login, Jumlah Gagal,
Jumlah Berhasil, Unique Username, Invalid User Count, Durasi Window (detik),
Login Rate (/s), Failed Ratio, Max Consecutive Failed, Label
```

### 2.2 Distribusi label

| Label | Jumlah baris | Persentase |
|---|---|---|
| Normal | 588.131 | 93,63% |
| Serangan | 30.057 | 4,79% |
| Perlu Ditinjau | 9.864 | 1,57% |

Rasio kelas mayoritas terhadap kelas Serangan sekitar **19,6 : 1**. Ini yang membuat akurasi menjadi metrik menyesatkan, dan dibuktikan pada bagian hasil.

### 2.3 Urutan baris file (penting untuk split)

Hasil audit urutan baris:

| Pemeriksaan | Hasil |
|---|---|
| Terurut menaik berdasarkan `IP Address` | **Ya** |
| Terurut menaik berdasarkan waktu | Tidak |
| Jumlah timestamp yang mundur di dalam blok IP yang sama | **0** |

Artinya file terurut **per IP, lalu per waktu di dalam IP tersebut**. Baris tidak urut kronologis secara global. Konsekuensi untuk split berurutan 64/16/20 sesuai arahan dosen:

| Bagian | Baris | IP unik | Rentang waktu | Normal | Serangan | Perlu Ditinjau |
|---|---|---|---|---|---|---|
| Train (64%) | 401.953 | 1.805 | 2026-09-20 s.d. 2026-10-30 | 376.321 | 18.931 | 6.701 |
| Validation (16%) | 100.488 | 87 | 2026-09-20 s.d. 2026-10-30 | 99.748 | **369** | 371 |
| Test (20%) | 125.611 | 841 | 2026-09-20 s.d. 2026-10-30 | 112.062 | 10.757 | 2.792 |

Karena file urut per IP, split berurutan di atas sama dengan **split berdasarkan blok IP**, bukan berdasarkan waktu. Setiap bagian tetap mencakup seluruh rentang tanggal. Konsekuensinya: test berisi **IP yang belum pernah dilihat** saat training, yang justru merupakan skenario deteksi realistis. Efek buruknya ada di validation: hanya **369 baris Serangan (0,37%)**. Jumlah sekecil itu membuat pemilihan hyperparameter (K dan C) tidak stabil secara statistik.

Sesuai instruksi, angka ini **tidak** diperbaiki diam-diam. Sebagai pembanding dijalankan dua skema split alternatif:

| Skema | Cara | Train | Validation | Test |
|---|---|---|---|---|
| `sequential` (utama, ikut dosen) | urut baris 64/16/20 | 401.953 | 100.488 (369 Serangan) | 125.611 |
| `stratified` (pembanding) | proporsi kelas dijaga di tiap bagian | 401.953 | 100.488 (4.809 Serangan) | 125.611 |
| `time` (pembanding) | urut waktu global 64/16/20 | 401.953 | 100.488 (2.627 Serangan) | 125.611 |

Alasan memakai keduanya: `stratified` memberi validation yang cukup besar untuk tuning, sedangkan `time` menguji kemampuan generalisasi ke masa depan (out-of-time), yang paling dekat dengan penggunaan nyata sistem deteksi.

### 2.4 Cek kewajaran fitur

| Kolom | Min | Maks | Rata-rata | Nilai unik |
|---|---|---|---|---|
| Total Login | 1 | 799 | 2,46 | 487 |
| Jumlah Gagal | 0 | 799 | 1,76 | 486 |
| Jumlah Berhasil | 0 | 35 | 0,71 | 16 |
| Unique Username | 1 | 239 | 1,33 | 39 |
| Invalid User Count | 0 | 389 | 0,35 | 118 |
| Durasi Window (detik) | 60 | 60 | 60,00 | **1** |
| Login Rate (/s) | 0,0167 | 13,3167 | 0,0410 | 487 |
| Failed Ratio | 0,0000 | 1,0000 | 0,3907 | 139 |
| Max Consecutive Failed | 0 | 799 | 1,72 | 484 |

Catatan hasil audit:

- `Durasi Window (detik)` **konstan 60** di seluruh baris, sehingga tidak punya daya beda. Kolom ini dibuang dari perhitungan efektif pada Skenario B.
- Relasi aritmetik antar kolom: `Total Login = Jumlah Gagal + Jumlah Berhasil` berlaku di 100% baris; `Max Consecutive Failed = Jumlah Gagal` di 627.669 dari 628.052 baris (99,94%), dengan korelasi 0,9946. `Login Rate (/s)` = `Total Login / 60` (selisih hanya pembulatan 6 desimal) dan `Failed Ratio` = `Jumlah Gagal / Total Login` (selisih hanya pembulatan 4 desimal).
- Aturan label terbukti persis sama dengan kondisi `Jumlah Gagal >= 5` **dan** `Jumlah Berhasil == 0`: 30.057 baris, tepat sama dengan jumlah label Serangan. Tidak ada satu pun baris Serangan yang punya `Jumlah Berhasil > 0`.

### 2.5 Pembuangan kelas Perlu Ditinjau (skenario biner)

Untuk klasifikasi biner, **9.864 baris** berlabel Perlu Ditinjau dibuang. Baris tersebut dibuang dari bagian mana pun ia berada (train 6.701, validation 371, test 2.792), sehingga jumlah baris biner menjadi 618.188. Kelas ini tetap dipakai pada skenario 3 kelas.

---

## 3. Metode

### 3.1 Skenario fitur

**Skenario A (mengikuti contoh dosen)**

```
Jumlah Gagal, Jumlah Berhasil
```

**Skenario B (usulan, membuang fitur trivial)**

```
Unique Username, Durasi Window (detik), Login Rate (/s), Invalid User Count,
Max Consecutive Failed
```

**Skenario C (uji kebocoran, hanya fitur bersih)**

```
Unique Username, Invalid User Count
```

Alasan pemilihan Skenario B: label dibuat oleh aturan deterministik yang hanya membaca `Jumlah Gagal` dan `Jumlah Berhasil` (`failed >= 5` dan `accepted == 0`). Fitur `Total Login`, `Failed Ratio`, dan turunannya juga menentukan label hampir secara langsung. Fitur semacam itu adalah **kebocoran label (label leakage)**: model tidak belajar pola serangan, melainkan menghafal aturan pembuat label. Skenario B menghapus seluruh fitur tersebut supaya skor yang didapat lebih mencerminkan pola perilaku, bukan hafalan aturan.

Alasan pemilihan Skenario C: audit pada bagian 2.4 menunjukkan Skenario B masih bocor karena `Max Consecutive Failed` hampir identik dengan `Jumlah Gagal` (korelasi 0,9946) dan `Login Rate` = `Total Login / 60`. Dua fitur itu masih membawa informasi label. Skenario C hanya menyisakan `Unique Username` dan `Invalid User Count`, yaitu dua kolom yang tidak dipakai menyusun label dan tidak bisa dipakai menghitung ulang `Jumlah Gagal` atau `Jumlah Berhasil`. Perbandingan A, B, dan C inilah yang menunjukkan berapa besar skor tinggi berasal dari kebocoran.

### 3.2 Pembagian data

Mengikuti arahan dosen 80/20 tanpa shuffle. Untuk keperluan pemilihan hyperparameter, bagian training dipecah lagi secara berurutan menjadi:

```
training 64% | validation 16% | test 20%
```

Validation dipakai untuk memilih K (K-NN) dan C serta class_weight (SVM). Setelah parameter terpilih, model **dilatih ulang pada gabungan training + validation (80%)** dan diuji **satu kali** pada test 20%. Test set tidak pernah dilihat selama pemilihan parameter.

### 3.3 Preprocessing

`StandardScaler` dari scikit-learn. Scaler di-fit **hanya pada data training**, lalu dipakai untuk mentransform validation dan test. Nilai rata-rata dan skala scaler disimpan di dalam file `.npz` tiap konfigurasi agar bisa ditelusuri.

### 3.4 K-NN

- `KNeighborsClassifier` dengan jarak Euclidean, `algorithm="brute"`, `n_jobs=-1`.
- Nilai K yang diuji: **1, 3, 5, 7, 9, 15**. K = 3 adalah nilai default materi dosen.
- Metrik pemilihan: F1 kelas Serangan untuk task biner, F1 macro untuk task 3 kelas.
- Seluruh proses tuning dan evaluasi memakai data penuh (tidak ada subsample), karena biaya komputasi masih wajar dengan 2 dan 5 fitur.

### 3.5 SVM

- SVM linear soft margin memakai `LinearSVC` (bukan kernel RBF), karena `SVC` murni tidak praktis untuk ratusan ribu baris. Kernel RBF tidak dicoba pada tugas ini.
- Grid `C` = **0,01; 0,1; 1; 10; 100**.
- `class_weight` dibandingkan antara `None` dan `"balanced"` untuk memperlihatkan pengaruh ketidakseimbangan kelas.
- `max_iter=20000`, `random_state=42`. Jumlah peringatan konvergensi dicatat di tabel validasi.
- Setelah C terbaik dipilih di validation, kedua opsi `class_weight` dilatih ulang pada training + validation dan dievaluasi di test, supaya perbedaan efeknya terlihat pada data uji.

### 3.6 Evaluasi

- Urutan kelas dalam confusion matrix: **Serangan dulu (baris/kolom pertama), lalu Normal**, sesuai slide dosen. Untuk 3 kelas: Serangan, Normal, Perlu Ditinjau. Dengan urutan ini TP berada di kiri atas.
- Metrik: confusion matrix (angka + heatmap PNG), TP/FN/FP/TN, accuracy, precision, recall, F1 kelas Serangan; untuk 3 kelas ditambah precision/recall/F1 per kelas serta macro, micro, dan weighted. Diverifikasi bahwa micro F1 sama dengan accuracy.
- Baseline "prediksi semua Normal" dihitung untuk memperlihatkan jebakan akurasi pada data tidak seimbang.
- Waktu training dan prediksi dicatat per konfigurasi.

### 3.7 Cara menjalankan

```
# dari root repo, sekali untuk seluruh rangkaian
.\ml\run_all.ps1

# atau per tahap
$py = "ml\.venv\Scripts\python.exe"
& $py ml\prepare_data.py --input hasil_auth_per_ip_60_detik\Auth_Per_IP_60_Detik.csv --outdir ml\output --splits sequential stratified time
& $py ml\train_knn.py --data ml\output\data\A_sequential_binary.npz --outdir ml\output
& $py ml\train_svm.py --data ml\output\data\A_sequential_binary.npz --outdir ml\output
& $py ml\evaluate.py --outdir ml\output
```

Lingkungan: Python 3.14, pandas 3.1.2, scikit-learn 1.10.0, matplotlib 3.11.2, joblib 1.6.0 (`ml/requirements.txt`). `random_state=42` dipakai di seluruh eksperimen.

---

## 4. Hasil

> Bagian ini diisi setelah seluruh run selesai. Angka diambil dari `ml/output/metrics_summary.csv` dan `ml/output/metrics_per_class.csv`; gambar dari `ml/output/confusion/`.

---

## 5. Pembahasan

> Diisi setelah angka hasil tersedia.

---

## 6. Keterbatasan

1. **Label dibuat oleh aturan hardcoded (label leakage).** Label sepenuhnya ditentukan oleh `Jumlah Gagal` dan `Jumlah Berhasil`. Semua fitur turunan keduanya (`Total Login`, `Failed Ratio`, `Login Rate`, dan `Max Consecutive Failed` yang korelasinya 0,9946) ikut membawa informasi label. Karena itu skor tinggi tidak boleh dibaca sebagai bukti model mampu mendeteksi serangan di dunia nyata, melainkan bukti model bisa mempelajari aturan pembuat label.
2. **Window brute force yang berhasil login tidak berlabel Serangan.** Syarat `accepted == 0` pada aturan label membuat percobaan brute force yang akhirnya tembus tidak pernah masuk kelas Serangan. Terbukti: tidak ada satu pun baris Serangan yang punya `Jumlah Berhasil > 0`. Justru kasus inilah yang paling berbahaya dari sudut pandang keamanan.
3. **Baris `message repeated N times` dibuang** pada tahap penyaringan, sehingga burst percobaan yang identik tidak terhitung penuh. Jumlah event sebenarnya lebih besar dari yang ada di dataset (under-count).
4. **Sekitar 2.044 event gagal tidak masuk dataset** karena timestamp-nya tidak cocok pola atau tidak valid.
5. **Kelas Perlu Ditinjau tidak punya ground truth yang jelas.** Kelas ini hanya muncul karena ambang label (`failed >= 3` tetapi belum mencapai 5), bukan karena definisi serangan yang independen. Metrik untuk kelas ini harus dibaca dengan hati-hati.
6. **Kernel RBF tidak diuji** dan SVM dibatasi pada bentuk linear, sesuai batasan praktis jumlah baris.
7. Kelas Perlu Ditinjau dibuang pada skenario biner (9.864 baris). Baris-baris tersebut di antaranya berisi 3-4 kegagalan gagal per menit, sehingga informasi tersebut hilang dari task biner.

---

## 7. Kesimpulan

> Diisi setelah angka hasil tersedia.
