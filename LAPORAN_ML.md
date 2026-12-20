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

Semua angka di bawah berasal dari file di `ml/output/`: `metrics_summary.csv`, `metrics_per_class.csv`, `val_knn_*.csv`, `val_svm_*.csv`, dan `confusion/*.png`.

### 4.1 Pemilihan hyperparameter di validation

Tuning memakai data penuh (tanpa subsample). Test set hanya dibuka satu kali di akhir.

**K-NN, task biner**

| Skenario | Split | K terbaik | F1 Serangan di validation |
|---|---|---|---|
| A | sequential | 1 | 1,0000 (semua K sama) |
| A | stratified | 1 | 1,0000 (semua K sama) |
| A | time | 1 | 1,0000 (semua K sama) |
| B | sequential | 1 | 1,0000 (semua K sama) |
| B | stratified | 1 | 1,0000 (K=15 turun ke 0,9997) |
| B | time | 1 | 1,0000 (K=15 turun ke 0,9998) |
| C | sequential | 1 | 0,7245 (K=15 jatuh ke 0,0348) |
| C | stratified | 3 | 0,8153 (K=1: 0,8017) |
| C | time | 7 | 0,9225 (K=1 dan K=3: 0,8902) |

**K-NN, task 3 kelas** (metrik = F1 macro validation): Skenario A K=1-3 (1,0000), Skenario B K=1-5 (0,9991), Skenario C sequential K=3 (0,7820), stratified K=5 (0,8426), time K=3 (0,8821).

**SVM, task biner**: C terbaik = **0,01** dengan `class_weight=none` di kesembilan konfigurasi. Jumlah peringatan konvergensi: **0** di semua run.

**SVM, task 3 kelas**: Skenario A memilih C=100 dengan `balanced` (sequential 1,0000; stratified 0,9999) dan C=0,01 (time 1,0000). Skenario B dan C memilih C=0,01 (F1 macro validation 0,5630-0,6515).

Catatan: pada Skenario C, K terbaik berbeda antar split (1, 3, dan 7). Ini efek validation berukuran kecil di split berurutan, dan alasan split `stratified` dijalankan sebagai pembanding.

### 4.2 Hasil test, task biner (Normal vs Serangan)

`class_weight=none`, urutan kelas: Serangan sebagai kelas positif.

| Skenario | Split | Model | Accuracy | Precision | Recall | F1 | TP | FN | FP | TN | Fit (s) | Pred (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | sequential | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 10.757 | 0 | 0 | 112.062 | 0,021 | 22,776 |
| A | sequential | SVM | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 10.757 | 0 | 0 | 112.062 | 0,216 | 0,002 |
| A | stratified | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 6.012 | 0 | 0 | 117.626 | 0,022 | 27,316 |
| A | stratified | SVM | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 6.012 | 0 | 0 | 117.626 | 0,197 | 0,002 |
| A | time | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 7.383 | 0 | 0 | 116.761 | 0,021 | 27,217 |
| A | time | SVM | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 7.383 | 0 | 0 | 116.761 | 0,287 | 0,002 |
| B | sequential | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 10.757 | 0 | 0 | 112.062 | 0,031 | 24,318 |
| B | sequential | SVM | 0,999984 | 0,999814 | 1,0000 | 0,999907 | 10.757 | 0 | 2 | 112.060 | 0,219 | 0,003 |
| B | stratified | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 6.012 | 0 | 0 | 117.626 | 0,033 | 29,545 |
| B | stratified | SVM | 0,999992 | 0,999834 | 1,0000 | 0,999917 | 6.012 | 0 | 1 | 117.625 | 0,276 | 0,003 |
| B | time | K-NN | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 7.383 | 0 | 0 | 116.761 | 0,022 | 28,127 |
| B | time | SVM | 1,0000 | 1,0000 | 1,0000 | 1,0000 | 7.383 | 0 | 0 | 116.761 | 0,329 | 0,003 |
| C | sequential | K-NN | 0,967798 | 0,998827 | 0,633076 | 0,774964 | 6.810 | 3.947 | 8 | 112.054 | 0,021 | 23,113 |
| C | sequential | SVM | 0,964338 | 1,000000 | 0,592823 | 0,744368 | 6.377 | 4.380 | 0 | 112.062 | 0,153 | 0,002 |
| C | stratified | K-NN | 0,984196 | 0,998036 | 0,676314 | **0,806266** | 4.066 | 1.946 | 8 | 117.618 | 0,021 | 25,062 |
| C | stratified | SVM | 0,982562 | 1,000000 | 0,641384 | 0,781516 | 3.856 | 2.156 | 0 | 117.626 | 0,191 | 0,002 |
| C | time | K-NN | 0,975818 | 0,997954 | 0,594609 | 0,745205 | 4.390 | 2.993 | 9 | 116.752 | 0,024 | 25,401 |
| C | time | SVM | 0,975367 | 1,000000 | 0,585805 | 0,738811 | 4.325 | 3.058 | 0 | 116.761 | 0,167 | 0,002 |

### 4.3 Hasil test, task 3 kelas (evaluasi One-vs-Rest)

`class_weight=none` untuk SVM, kecuali Skenario A yang memakai C terbaik dari validation (C=100, `none`). Micro F1 diverifikasi sama dengan accuracy di seluruh konfigurasi.

| Skenario | Split | Model | Accuracy | F1 macro | F1 Serangan | F1 Normal | F1 Perlu Ditinjau |
|---|---|---|---|---|---|---|---|
| A | sequential | K-NN | 1,000000 | 1,000000 | 1,000000 | 1,000000 | 1,000000 |
| A | sequential | SVM | 0,993233 | 0,927480 | 0,961992 | 1,000000 | 0,820448 |
| A | stratified | K-NN | 1,000000 | 1,000000 | 1,000000 | 1,000000 | 1,000000 |
| A | stratified | SVM | 0,995168 | 0,923384 | 0,951944 | 1,000000 | 0,818209 |
| A | time | K-NN | 1,000000 | 1,000000 | 1,000000 | 1,000000 | 1,000000 |
| A | time | SVM | 0,988329 | 0,659538 | 0,982370 | 0,994883 | 0,001362 |
| B | sequential | K-NN | 0,999992 | 0,999925 | 0,999954 | 1,000000 | 0,999821 |
| B | sequential | SVM | 0,962328 | 0,606276 | 0,832570 | 0,986257 | 0,000000 |
| B | stratified | K-NN | 0,999904 | 0,998678 | 0,999086 | 0,999996 | 0,996951 |
| B | stratified | SVM | 0,984762 | 0,655291 | 0,909944 | 0,996932 | 0,058997 |
| B | time | K-NN | 0,999992 | 0,999864 | 0,999932 | 1,000000 | 0,999659 |
| B | time | SVM | 0,988321 | 0,647345 | 0,944601 | 0,997433 | 0,000000 |
| C | sequential | K-NN | 0,955020 | 0,779244 | 0,748889 | 0,977336 | 0,611506 |
| C | sequential | SVM | 0,943206 | 0,564848 | 0,722980 | 0,971563 | 0,000000 |
| C | stratified | K-NN | 0,977088 | 0,829070 | 0,783883 | 0,988864 | 0,714462 |
| C | stratified | SVM | 0,967224 | 0,577505 | 0,747801 | 0,984714 | 0,000000 |
| C | time | K-NN | 0,971260 | **0,830661** | 0,733174 | 0,985419 | 0,773390 |
| C | time | SVM | 0,964088 | 0,569962 | 0,728020 | 0,981866 | 0,000000 |

Temuan yang menonjol: SVM **sama sekali tidak pernah memprediksi kelas Perlu Ditinjau** pada Skenario B (sequential dan time) dan seluruh Skenario C (F1 = 0,000000), sementara K-NN masih mencapai F1 0,611506-0,773390 di kelas yang sama.

### 4.4 Pengaruh `class_weight` (task biner)

Pada Skenario A hasilnya identik 1,0000 di semua konfigurasi, sehingga tidak informatif. Yang informatif ada di Skenario B dan C.

| Skenario | Split | class_weight | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| C | sequential | none | 0,964338 | 1,000000 | 0,592823 | 0,744368 |
| C | sequential | balanced | 0,949356 | 0,745111 | 0,641071 | 0,689186 |
| C | stratified | none | 0,982562 | 1,000000 | 0,641384 | 0,781516 |
| C | stratified | balanced | 0,973851 | 0,752590 | 0,688623 | 0,719187 |
| C | time | none | 0,975367 | 1,000000 | 0,585805 | 0,738811 |
| C | time | balanced | 0,965161 | 0,767121 | 0,594745 | 0,670024 |
| B | sequential | none | 0,999984 | 0,999814 | 1,000000 | 0,999907 |
| B | sequential | balanced | 0,999967 | 0,999628 | 1,000000 | 0,999814 |

Pola yang konsisten: `balanced` **menaikkan recall** kelas Serangan di Skenario C (0,5928 → 0,6411; 0,6414 → 0,6886), tetapi **menurunkan precision** (1,0000 → 0,7451; 1,0000 → 0,7526) dan **menurunkan F1** (0,7444 → 0,6892; 0,7815 → 0,7192).

### 4.5 Baseline "prediksi semua Normal"

| Split | Task | Accuracy | Recall Serangan | TP | FN | FP | TN |
|---|---|---|---|---|---|---|---|
| sequential | biner | 0,912416 | 0,000000 | 0 | 10.757 | 0 | 112.062 |
| stratified | biner | 0,951374 | 0,000000 | 0 | 6.012 | 0 | 117.626 |
| time | biner | 0,940529 | 0,000000 | 0 | 7.383 | 0 | 116.761 |
| sequential | 3 kelas | 0,892135 | 0,000000 | 0 | 10.757 | 0 | 112.062 |
| stratified | 3 kelas | 0,936431 | 0,000000 | 0 | 6.012 | 0 | 117.626 |
| time | 3 kelas | 0,929544 | 0,000000 | 0 | 7.383 | 0 | 116.761 |

Baseline ini tidak melakukan apa pun, tetapi mendapat accuracy 89,2-95,1% dan recall kelas Serangan 0.

### 4.6 Perbandingan ringkas K-NN vs SVM

| Aspek | K-NN | SVM (LinearSVC) |
|---|---|---|
| F1 Serangan terbaik, Skenario A/B (biner) | 1,000000 | 1,000000 |
| F1 Serangan terbaik, Skenario C (biner) | **0,806266** (stratified) | 0,781516 (stratified) |
| F1 macro terbaik, Skenario C (3 kelas) | **0,830661** (time) | 0,577505 (stratified) |
| Waktu fit (data penuh 502.441 baris) | 0,018-0,038 s | 0,153-1,645 s |
| Waktu prediksi test 125.611 baris | 22,8-136,8 s | 0,002-0,008 s |
| Peringatan konvergensi | tidak ada | 0 |

K-NN memprediksi sekitar **12.000 kali lebih lambat** pada data uji berukuran 125.611 baris, dengan keunggulan F1 sekitar 0,02-0,25 poin.

### 4.7 Confusion matrix

Heatmap PNG untuk seluruh konfigurasi ada di `ml/output/confusion/`. Contoh yang paling penting untuk dibaca:

| File | Isi |
|---|---|
| `confusion/knn_A_sequential_binary.png` | Skor sempurna Skenario A (kebocoran label) |
| `confusion/svm_B_sequential_multi_C0.01_cwnone.png` | SVM gagal di kelas Perlu Ditinjau (F1 0,000000) |
| `confusion/knn_C_stratified_binary.png` | Hasil jujur terbaik task biner (F1 0,806266) |
| `confusion/knn_C_time_multi.png` | Hasil jujur terbaik task 3 kelas (F1 macro 0,830661) |
| `confusion/svm_C_sequential_binary_C0.01_cwbalanced.png` | Efek `balanced` (precision turun, recall naik) |

---

## 5. Pembahasan

### 5.1 Skor sempurna di Skenario A dan B adalah kebocoran label

Di Skenario A, seluruh konfigurasi (K-NN dan SVM, tiga skema split, dua task) menghasilkan F1 kelas Serangan **1,0000** dengan FP = 0 dan FN = 0. Skenario B hampir sama: F1 0,9998-1,0000, dengan hanya 1-4 kesalahan pada 125.611 baris.

Ini bukan prestasi model. Label dibuat oleh aturan `Jumlah Gagal >= 5` dan `Jumlah Berhasil == 0`, sedangkan Skenario A memakai dua kolom itu sebagai fitur. Model hanya perlu mempelajari satu perbandingan sederhana, dan ia memang mempelajarinya. Bukti pendukung dari audit: jumlah baris Serangan (30.057) persis sama dengan jumlah baris yang memenuhi kondisi aturan itu, dan tidak ada satu pun baris Serangan yang punya `Jumlah Berhasil > 0`.

Skenario B masih bocor karena `Max Consecutive Failed` korelasinya 0,9946 dengan `Jumlah Gagal`, dan `Login Rate` = `Total Login / 60`. Menghapus `Jumlah Gagal` dari fitur tidak menghapus informasi `Jumlah Gagal`, karena informasinya ada di kolom lain.

### 5.2 Skenario C menunjukkan performa yang sebenarnya

Begitu fitur yang menyusun label dibuang (sisanya `Unique Username` dan `Invalid User Count`), skor langsung jatuh ke kisaran nyata:

| Task | K-NN (terbaik) | SVM (terbaik) |
|---|---|---|
| Biner, F1 Serangan | 0,806266 | 0,781516 |
| 3 kelas, F1 macro | 0,830661 | 0,577505 |

Selisih F1 biner antara Skenario B dan C di split `stratified`: 0,999917 → 0,781516 untuk SVM. Artinya sekitar **0,22 poin F1** dari skor di Skenario B berasal dari kebocoran, bukan dari kemampuan mendeteksi.

Yang juga perlu dibaca dari Skenario C adalah bentuk kesalahannya. SVM `class_weight=none` mendapat precision **1,000000** tetapi recall hanya **0,5858-0,6414** (FN 2.156-4.380 window). K-NN sedikit lebih seimbang: precision 0,9980 dengan recall 0,5946-0,6763 dan FP hanya 8-9 baris. Jadi di Skenario C, model SVM bersikap sangat konservatif: kalau ia menandai sesuatu sebagai serangan, hampir selalu benar, tetapi ia melewatkan sekitar 40% window serangan.

Perlu dicatat juga: `Unique Username` (korelasi +0,68 terhadap label) dan `Invalid User Count` (+0,49) memang membawa sinyal perilaku yang nyata — brute force biasanya mencoba banyak username berbeda di satu window. Sinyal itu tidak sempurna, tetapi bukan kebocoran. Justru inilah sinyal yang paling dekat dengan "pola serangan".

### 5.3 Kelas Perlu Ditinjau adalah kelas yang tidak bisa diprediksi SVM

Di task 3 kelas, SVM `class_weight=none` **tidak pernah sekali pun** memprediksi kelas Perlu Ditinjau pada Skenario B dan C, sehingga F1-nya 0,000000, walaupun accuracy-nya tetap 94,3-98,8%. K-NN masih mendapat F1 0,611506-0,773390 di kelas tersebut.

Alasannya masuk akal: kelas Perlu Ditinjau didefinisikan oleh ambang `failed >= 3` tetapi bukan serangan, yaitu wilayah abu-abu tipis di antara dua kelas lain. SVM linear mencari satu hyperplane pemisah, dan pada data tidak seimbang kelas minoritas ini kalah secara geometris. Akibatnya accuracy terlihat bagus sementara satu kelas hilang total — contoh paling jelas kenapa accuracy sendirian tidak layak dipakai.

### 5.4 Model mana yang lebih baik

Untuk kualitas prediksi, **K-NN lebih baik**: F1 biner 0,806266 vs 0,781516, dan F1 macro 3 kelas 0,830661 vs 0,577505. Selisih terbesar justru di kelas Perlu Ditinjau (0,714-0,773 vs 0,000).

Untuk biaya komputasi, **SVM jauh lebih baik**: prediksi 125.611 baris memerlukan 0,002-0,008 s, sedangkan K-NN 22,8-136,8 s, atau sekitar 12.000 kali lebih lambat. Waktu fit SVM lebih tinggi (0,15-1,65 s vs 0,02-0,04 s), tetapi keduanya tidak berarti dibanding waktu prediksi. SVM juga terlatih sekali dengan 0 peringatan konvergensi.

Untuk sistem pemantauan yang memproses trafik berkelanjutan, SVM adalah pilihan praktis. K-NN layak dipertimbangkan hanya jika kelas Perlu Ditinjau perlu dideteksi juga dan waktu prediksi tidak jadi masalah. Catatan tambahan: K-NN menyimpan seluruh data training sebagai model, sehingga biaya prediksi tumbuh seiring bertambahnya data, sementara SVM hanya menyimpan satu vektor bobot per kelas.

### 5.5 Arti FN dan FP dalam konteks keamanan siber

- **FN (serangan tidak terdeteksi)** adalah kegagalan yang paling mahal. Di Skenario C, SVM `class_weight=none` melewatkan 3.058 dari 7.383 window serangan (recall 0,5858). Dampak nyatanya: brute force berjalan tanpa alarm, dan satu-satunya pertahanan yang tersisa adalah password yang kuat atau lockout SSH.
- **FP (alarm palsu)** membebani operasi. Pada Skenario C, K-NN hanya menghasilkan 8-9 FP dari 116.752-117.626 baris Normal. Angka ini sangat rendah, jadi dalam kasus ini FP bukan masalah utama.
- Karena FP sangat murah dan FN mahal, arah yang benar adalah menaikkan recall lebih agresif. Percobaan `class_weight=balanced` memang melakukan itu — recall naik dari 0,5858 ke 0,6411 di split `sequential` — tetapi precision jatuh dari 1,0000 ke 0,7451, sehingga F1 malah turun (0,7444 → 0,6892). Artinya menyeimbangkan bobot kelas bukan cara yang efisien di sini; yang lebih tepat adalah menurunkan threshold keputusan sehingga lebih banyak window masuk daftar tinjauan, lalu menyaringnya dengan triage berjenjang.
- Perlu diingat juga bahwa "serangan" di dataset ini hanyalah window dengan ≥5 kegagalan. Jumlah FN yang tinggi pada Skenario C sebagian mencerminkan label yang memang tidak bisa diprediksi dari fitur yang tersisa, bukan model yang gagal bekerja.

### 5.6 Dataset tidak seimbang membuat accuracy menyesatkan

Baseline "prediksi semua Normal" mendapat accuracy **0,912416-0,951374** pada task biner tanpa mendeteksi satu pun serangan (recall 0,000000, TP 0). Bandingkan dengan SVM terbaik di Skenario C (`stratified`): accuracy 0,982562, F1 Serangan 0,781516, recall 0,641384. Kalau penilaian memakai accuracy saja, selisih 0,9514 vs 0,9826 terlihat kecil padahal yang membedakan hanya satu angka: model benar-benar menangkap 3.856 dari 6.012 serangan, sementara baseline menangkap nol.

Alasannya: kelas Serangan hanya 4,79% dari data, jadi kesalahan di kelas itu hampir tidak terlihat di accuracy. Untuk dataset seperti ini, metrik yang harus dipakai adalah **precision, recall, dan F1 kelas Serangan** (kelas minoritas), bukan accuracy. Ini juga menjelaskan kenapa satu kelas bisa hilang total (F1 0,000000) sementara accuracy tetap di atas 94%.

### 5.7 Efek pilihan skema split

Split berurutan sesuai arahan dosen ternyata berarti split per blok IP, karena file terurut per IP. Akibatnya validation hanya berisi 369 baris Serangan (0,37%), jauh dari cukup untuk memilih hyperparameter secara stabil. Ini terlihat dari Skenario C: K terbaik di `sequential` adalah 1 (F1 0,7245), sedangkan di `stratified` 3 (0,8153) dan di `time` 7 (0,9225), dan kurva K di `sequential` menurun sangat tajam (K=15 tinggal 0,0348).

Kabar baiknya, keputusan di Skenario A dan B tetap konsisten (K=1, C=0,01) karena hampir semua pilihan memberi hasil sempurna, sehingga kesimpulan utama tidak berubah. Split `stratified` memberi validation terbesar (4.809 Serangan) dan hasil test-nya paling baik untuk Skenario C biner, yang mengindikasikan tuning di sana lebih masuk akal.

Split `time` (out-of-time) memberi hasil yang hampir setara dengan `sequential` di Skenario C (F1 biner 0,745205 vs 0,774964). Artinya model tidak kehilangan banyak kemampuan ketika diuji pada periode waktu yang lebih baru, dan tidak ada bukti kuat perubahan pola perilaku penyerang sepanjang 20 September sampai 30 Oktober 2026.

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

1. **Kedua model bekerja sesuai spesifikasi tugas, tetapi skor tingginya belum berarti deteksi berhasil.** K-NN dan SVM menghasilkan F1 kelas Serangan 1,0000 di Skenario A dan ±0,9999 di Skenario B pada task biner, untuk ketiga skema split. Angka itu berasal dari label leakage: label disusun dari `Jumlah Gagal` dan `Jumlah Berhasil`, dan fitur Skenario A/B masih membawa informasi kedua kolom tersebut.
2. **Performa jujur terlihat setelah fitur yang bocor dibuang (Skenario C).** Task biner: K-NN F1 0,745205-0,806266, SVM 0,738811-0,781516. Task 3 kelas: K-NN F1 macro 0,779244-0,830661, SVM 0,564848-0,577505. SVM tetap presisi (precision 1,000000) tetapi melewatkan sekitar 36-41% window serangan (recall 0,5858-0,6414).
3. **Kelas Perlu Ditinjau tidak dapat diprediksi SVM.** SVM tidak pernah memprediksi kelas tersebut di Skenario B dan C (F1 0,000000) sementara accuracy tetap 94,3-98,8%. K-NN masih mencapa F1 0,611506-0,773390. Ini bukti paling jelas bahwa kelas minoritas bisa hilang tanpa terlihat di accuracy.
4. **Accuracy memang menyesatkan pada dataset ini.** Baseline yang selalu menjawab Normal mendapat accuracy 0,912416-0,951374 dengan recall Serangan 0,000000. Metrik yang layak dipakai adalah precision, recall, dan F1 kelas Serangan.
5. **Pilihan model bergantung pada tujuan.** K-NN lebih akurat (F1 biner +0,025, F1 macro 3 kelas +0,25) tetapi prediksinya sekitar 12.000 kali lebih lambat (22,8-136,8 s vs 0,002-0,008 s untuk 125.611 baris). SVM adalah pilihan praktis untuk pemantauan berkelanjutan; K-NN hanya unggul bila kelas Perlu Ditinjau harus ikut terdeteksi.
6. **`class_weight=balanced` bukan solusi imbalance yang tepat di sini.** Recall naik (0,5858 → 0,6411) tetapi precision jatuh (1,0000 → 0,7451) dan F1 turun (0,7444 → 0,6892). Untuk menangkap lebih banyak serangan, menurunkan threshold keputusan lebih tepat daripada menyeimbangkan bobot kelas.
7. **Split berurutan sesuai arahan dosen membuat validation hanya berisi 369 baris Serangan**, sehingga pemilihan K jadi tidak stabil di Skenario C (K terbaik 1, 3, dan 7 di tiga split berbeda). Split `stratified` dan `time` dijalankan sebagai pembanding, dan hasil test ketiganya tidak mengubah kesimpulan utama. Split `time` memberi hasil hampir setara dengan `sequential`, jadi tidak ada indikasi perubahan pola penyerang sepanjang periode data.

### Langkah lanjutan yang disarankan

1. **Perbaiki label, bukan model.** Label saat ini adalah aturan, bukan kebenaran lapangan. Ground truth independen (misalnya verdict fail2ban, daftar insiden, atau reputasi IP dari sumber luar) akan membuat klaim deteksi punya dasar.
2. **Tambah fitur perilaku, kurangi fitur turunan.** Fitur yang berguna untuk deteksi adalah pola lintas waktu (interval antar percobaan, entropi username, jumlah IP unik per username, pola jam), bukan agregat satu window yang bisa dihitung ulang dari `Jumlah Gagal`.
3. **Perbaiki pipeline hulu.** Ekspansi baris `message repeated N times` dan perbaikan pola `FAILED_INVALID_USER` (lihat `laporan.md` bagian 6) akan menambah jumlah sinyal yang hilang saat ini.
4. **Pilih model sesuai kebutuhan operasi.** Jika targetnya menangkap semua percobaan, pakai SVM dengan threshold rendah dan lapisan triage; jika targetnya keputusan otomatis berpresisi tinggi, SVM dengan threshold bawaan sudah cukup (FP 0-9 per 117 ribu baris).
