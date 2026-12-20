# Laporan Analisis Auth Log Per IP Window 60 Detik

**Mata kuliah:** CyberSecurity (Semester 5)
**Repo:** https://github.com/ArdhikaTama/tugas_60_ip.git
**Anggota kelompok:** lihat `NAMA_KELOMPOK`

| Nama | NIM |
|---|---|
| Ardhika Sisna Tama | 2411501774 |
| M. Fajri Afriansyah Ghifary | 2411501741 |
| Mahesa Surya Sandika | 2411500917 |
| Raja Bagus Sinar Ramadhan | 2411501725 |
| Rakha Fernandes | 2411501113 |

---

## 1. Ringkasan

Proyek ini membangun **pipeline analisis log SSH** (`auth.log`) menjadi dataset terstruktur per IP address dengan window 60 detik, lalu memberi label tiap window sebagai **Serangan**, **Normal**, atau **Perlu Ditinjau**.

Pipeline terdiri dari 4 script Python berurutan, semuanya memakai standard library (tanpa dependensi eksternal). Hasil akhir: 628.052 baris window dari 2.731 IP unik, rentang log 20 September 2026 sampai 30 Oktober 2026.

Tujuan analisis: mendeteksi pola **brute force SSH** dengan melihat kepadatan kegagalan login per IP dalam satuan waktu, bukan sekadar menghitung total kegagalan.

---

## 2. Alur Pipeline

Urutan eksekusi wajib seperti di bawah, karena output satu script menjadi input script berikutnya.

| # | Script | Input | Output | Fungsi |
|---|---|---|---|---|
| 1 | `filter_auth.py` | `auth.log` | `filtered_auth.log`, `filtered_auth.csv` | Filter 3 kategori event: Accepted password, Failed invalid user, Failed password |
| 2 | `remove_repeated.py` | `filtered_auth.log` | `filtered_auth_clean.log` | Hapus baris `message repeated X times` |
| 3 | `filter_per_ip_60s.py` | `filtered_auth_clean.log` | `dataset_per_ip_60s.csv`, `dataset_per_ip_60s.txt` | Versi lama: grouping per IP, window 60 detik bergulir, tanpa label |
| 4 | `filter_auth_repeated_60s.py` | `filtered_auth_clean.log` (path hardcoded) | folder `hasil_auth_per_ip_60_detik/` | Versi final: bucket per IP per menit kalender + labeling |

Script nomor 4 adalah hasil akhir yang dipakai. Script nomor 3 adalah iterasi sebelumnya; outputnya (`dataset_per_ip_60s.*`) tidak ada di dalam repo.

---

## 3. Detail Setiap Script

### 3.1 `filter_auth.py`

Tahap penyaringan awal. Semua pola regex memakai flag `IGNORECASE`.

Pola yang dikenali:

| Kategori | Pola regex |
|---|---|
| `ACCEPTED_PASSWORD` | `Accepted password` |
| `FAILED_INVALID_USER` | `Failed invalid user` |
| `FAILED_PASSWORD` | `Failed password` |

Urutan pengecekan: ACCEPTED → FAILED_INVALID_USER → FAILED_PASSWORD. Baris yang tidak cocok dibuang.

Output dua bentuk:
- `filtered_auth.log` — semua event cocok digabung dalam satu file teks (input tahap 2).
- `filtered_auth.csv` — dua kolom: `category,log`.

Script menampilkan rekap jumlah per kategori di akhir eksekusi.

### 3.2 `remove_repeated.py`

Membersihkan baris agregasi rsyslog. Pola: `message repeated \d+ times?`.

Argumen: `input` (posisional) dan `-o/--output` (default `filtered_auth_clean.log`).

Tujuan: agar satu baris tidak terhitung sebagai satu event tunggal saat grouping.

### 3.3 `filter_per_ip_60s.py` (versi lama)

Pendekatan: **window bergulir berjangkar event**.

1. Baca semua baris, ambil timestamp dengan regex `^([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{2}:\d{2}:\d{2})`. Tahun di-hardcode `2026`.
2. Cocokkan event Failed (`Failed password for [invalid user] <user> from <ip>`) atau Accepted (`Accepted password for <user> from <ip>`). Event lain dilewati.
3. Kelompokkan event per IP address.
4. Sort event per IP berdasarkan waktu.
5. Potong menjadi kelompok: window dimulai pada event pertama, event berikutnya masuk selama `elapsed <= 60` detik. Lewat 60 detik, buka kelompok baru.
6. Hitung fitur per kelompok.

Fitur output: `Kelompok` (IP), `Event Ke`, `Total`, `Gagal`, `Berhasil`, `User Unik`, `Durasi (s)`, `Login Rate (/s)`, `Failed Rate`.

Catatan teknis: `Login Rate` memakai `total / max(duration, 1)` untuk menghindari pembagian nol saat beberapa event punya timestamp identik.

Tidak ada labeling di script ini.

### 3.4 `filter_auth_repeated_60s.py` (versi final)

Pendekatan: **bucket per IP per menit kalender** (`window_start = timestamp.replace(second=0, microsecond=0)`). Lebih sederhana dan konsisten untuk dataset siap-ML dibanding window bergulir.

Perbedaan dan tambahan dibanding versi lama:

- Kunci kelompok = pasangan `(ip, window_start)`.
- Script menangani sendiri baris `message repeated` (skip + hitung), jadi tahap `remove_repeated.py` sebenarnya hanya dibutuhkan untuk versi lama.
- Logika pergantian tahun: bila bulan sebelumnya 12 dan bulan sekarang 1, tahun naik satu.
- Fitur tambahan: `Invalid User Count` (jumlah event dengan penanda `invalid user`) dan `Max Consecutive Failed` (counter berjalan, di-reset ketika ada event Accepted).
- `Failed Ratio` = jumlah gagal / total login.

**Aturan labeling** (hardcoded, tiga kelas):

| Kondisi | Label |
|---|---|
| `accepted == 0` **dan** `failed >= 5` | Serangan |
| `failed < 3` | Normal |
| sisanya | Perlu Ditinjau |

Header dataset final (13 kolom):

```
IP Address, Interval Mulai, Interval Selesai, Total Login, Jumlah Gagal,
Jumlah Berhasil, Unique Username, Invalid User Count, Durasi Window (detik),
Login Rate (/s), Failed Ratio, Max Consecutive Failed, Label
```

Output yang dihasilkan:
- `hasil_auth_per_ip_60_detik/Auth_Per_IP_60_Detik.csv` — dataset penuh.
- `hasil_auth_per_ip_60_detik/Label_Serangan/` — `Label_Serangan.csv` + `.txt`.
- `hasil_auth_per_ip_60_detik/Label_Normal/` — `Label_Normal.csv` + `.txt`.
- `hasil_auth_per_ip_60_detik/Label_Perlu_Ditinjau/` — `Label_Perlu_Ditinjau.csv` + `.txt`.

Semua CSV memakai encoding `utf-8-sig` (kompatibel Excel). File TXT berisi tabel berformat kolom rata.

---

## 4. Hasil

### 4.1 Hasil tahap penyaringan

- Rentang log: **2026-09-20 sampai 2026-10-30**.
- Host asal log: `bros` (daemon `sshd`).
- `filtered_auth.csv` (176 MB): **1.548.779 event**.

| Kategori | Jumlah |
|---|---|
| Failed password | 1.105.870 |
| Accepted password | 442.909 |
| Failed invalid user | **0** |

### 4.2 Hasil dataset window 60 detik

- `Auth_Per_IP_60_Detik.csv` (56 MB): **628.052 baris window**.
- **2.731 IP unik**.
- Total login tercatat: 1.546.735 (1.103.826 gagal, 442.909 berhasil).
- Selisih ±2.044 event gagal antara tahap 1 dan dataset akhir: baris dengan timestamp tidak valid atau tidak cocok pola.

### 4.3 Distribusi label

| Label | Jumlah baris | Persentase |
|---|---|---|
| Normal | 588.131 | 93,6% |
| Serangan | 30.057 | 4,8% |
| Perlu Ditinjau | 9.864 | 1,6% |

Dataset sangat tidak seimbang (imbalanced), hal yang wajar untuk data trafik nyata.

### 4.4 Temuan IP

- **386 IP** memiliki minimal satu window berlabel Serangan.
- Sepuluh IP paling banyak berlabel Serangan:

| Peringkat | IP | Jumlah window Serangan |
|---|---|---|
| 1 | 36.67.6.139 | 1.244 |
| 2 | 101.47.14.215 | 959 |
| 3 | 171.221.205.30 | 941 |
| 4 | 180.252.171.183 | 567 |
| 5 | 77.239.124.152 | 405 |
| 6 | 36.69.69.76 | 400 |
| 7 | 187.192.159.221 | 396 |
| 8 | 200.187.190.59 | 377 |
| 9 | 109.160.32.124 | 360 |
| 10 | 109.160.32.143 | 336 |

- Sebaliknya, IP paling aktif secara total justru berlabel Normal. Contoh `211.176.49.103` dengan 11.738 window. Artinya aktivitasnya tersebar tipis dan tidak membentuk burst, sehingga tidak memenuhi ambang `failed >= 5` per menit.

Kesimpulan analitis: **metrik burst per satuan waktu lebih informatif daripada total percobaan**. IP dengan volume besar belum tentu penyerang; IP dengan percobaan padat dalam satu menit justru indikatif brute force.

---

## 5. Artefak Repository

| File/Folder | Ukuran | Keterangan |
|---|---|---|
| `filtered_auth.zip` | 15,6 MB | Berisi `filtered_auth.log` (150 MB) |
| `filtered_auth_clean.zip` | 15,6 MB | Berisi `filtered_auth_clean.log` (150 MB) |
| `filtered_auth.csv` | 176,5 MB | Hasil tahap 1 |
| `hasil_auth_per_ip_60_detik/Auth_Per_IP_60_Detik.csv` | 55,6 MB | Dataset final |
| `hasil_auth_per_ip_60_detik/Label_Normal/Label_Normal.csv` | 52,0 MB | 588.131 baris |
| `hasil_auth_per_ip_60_detik/Label_Serangan/Label_Serangan.csv` | 2,7 MB | 30.057 baris |
| `hasil_auth_per_ip_60_detik/Label_Perlu_Ditinjau/….csv` | 0,9 MB | 9.864 baris |
| `Auth_Per_IP_60_Detik.csv` (root) | 55,6 MB | **Duplikat identik** dari file di folder hasil (sha256 `f35dcab8…`) |

Pengelolaan file besar:
- `.gitattributes` mengaktifkan **Git LFS** untuk `*.csv` dan `*.txt`.
- Objek LFS tersimpan lokal di `.git/lfs` (8 file, 362 MB).
- Pointer LFS sudah masuk ke commit, sehingga clone di mesin lain butuh `git lfs pull`.

Riwayat commit:

| Commit | Pesan |
|---|---|
| `0ece494` | Initial commit: tugas analisis auth per IP 60 detik |
| `c82bec3` | Track large CSV and TXT files with Git LFS |

---

## 6. Kendala dan Temuan Bug

Ini bagian yang perlu diperbaiki bila proyek dilanjutkan.

1. **Input asli tidak ada di working tree.** `auth.log`, `filtered_auth.log`, dan `filtered_auth_clean.log` hanya tersedia di dalam zip. Pipeline tidak bisa dijalankan ulang tanpa extract terlebih dahulu.
2. **Kategori `FAILED_INVALID_USER` tidak pernah terisi.** Pola `"Failed invalid user"` tidak cocok dengan format log SSH asli, yaitu `"Failed password for invalid user <nama> from <ip>"`. Bukti: hitungan kategori tersebut 0 di `filtered_auth.csv`. Akibatnya informasi invalid user tenggelam di kategori `FAILED_PASSWORD`.
3. **Baris `message repeated N times` dibuang, bukan diperluas.** Baris ini justru menandai percobaan berulang cepat, inti dari brute force. Pembuangan menyebabkan jumlah event di dataset lebih kecil dari kejadian sebenarnya (under-count). Pengaruh ke label belum diukur.
4. **Aturan label mengabaikan login berhasil.** Syarat `accepted == 0` membuat window yang berisi brute force sampai tembus (ada Accepted) tidak pernah berlabel Serangan, melainkan jatuh ke Perlu Ditinjau. Ini celah deteksi.
5. **Script final tidak punya antarmuka CLI.** `filter_auth_repeated_60s.py` menulis path input sebagai konstanta, berbeda dari tiga script lain yang memakai `argparse` atau `sys.argv`. Sulit dipakai ulang di dataset lain.
6. **Duplikasi artefak dan kode.** Dataset final disimpan dua kali (root dan folder hasil), dan dua script window 60 detik yang hampir sama disimpan berdampingan sehingga membingungkan mana yang final.
7. **Tahun di-hardcode `2026`** pada kedua script window 60 detik. Log tahun berikutnya akan menghasilkan tanggal yang salah.

---

## 7. Rencana Lanjutan

Tiga opsi arah pengembangan, pilih salah satu.

**Opsi A — Menyelesaikan tugas saja**
- Tulis `README.md` berisi alur pipeline, angka hasil, dan kesimpulan.
- Hapus duplikat `Auth_Per_IP_60_Detik.csv` di root.
- Tidak perlu menjalankan ulang pipeline.

**Opsi B — Dilanjutkan ke pemodelan / klasifikasi**
- Perbaiki ekstraksi baris `message repeated` agar dihitung sebagai N event.
- Ganti aturan label dengan definisi eksplisit milik sendiri (misalnya ambang `failed >= 5` per menit **tanpa** syarat `accepted == 0`).
- Split train/test, tangani ketidakseimbangan kelas, pakai label tiga kelas yang sudah ada sebagai baseline.

**Opsi C — Membuat pipeline reprodusibel**
- Extract zip, tambahkan `argparse` pada script final.
- Buat satu skrip orkestrasi (`run.ps1` atau `run.sh`) yang menjalankan 4 script berurutan.
- Catat bahwa seluruh pipeline hanya memakai standard library, sehingga `requirements.txt` boleh kosong.
- Pastikan `git lfs push` dilakukan agar dataset 362 MB benar-benar tersedia di remote.

---

## 8. Kesimpulan

Proyek sudah menyelesaikan rantai lengkap dari log mentah SSH sampai dataset berlabel siap analisis. Kekuatan utamanya ada pada pemilihan fitur per window (login rate, failed ratio, max consecutive failed), yang menangkap karakter burst brute force lebih baik daripada hitungan total. Kelemahan utamanya ada pada dua titik: pembuangan baris `message repeated` yang menghilangkan sebagian event, dan syarat label `accepted == 0` yang melewatkan serangan berhasil. Kedua hal itu adalah prioritas pertama bila proyek dilanjutkan.
