# PitchTrack

Dashboard lokal untuk mendeteksi orang di video sepak bola, mempertahankan ID lintas frame, dan merender kotak serta jejak ke video MP4. Tidak membutuhkan akun atau API berbayar.

## Menjalankan di Windows

1. Siapkan Python 3.11 x64, FFmpeg dan FFprobe di PATH.
2. Klik dua kali **Mulai.bat**. Pada pemasangan awal skrip membuat lingkungan virtual, mengunduh paket Python dan bobot YOLO11n dan OSNet, serta membuka [dashboard lokal](http://127.0.0.1:8765/). Jika dependensi dan model sudah ada, semua pemrosesan dapat dilakukan offline.
3. Biarkan terminal terbuka. Pilih **Unggah video**, pilih file, lalu **Mulai tracking**. Batas per unggahan 2 GiB, resolusi hingga 4K. Klip pendek lebih cepat diuji di CPU.
4. Bandingkan **Asli** dengan **Hasil tracking**. Pilih **Buka hasil**, **Unduh video**, atau **Unduh JSON**. Setiap pekerjaan memiliki folder sendiri di `data/<id>/`. Hapus salinan proyek melalui Riwayat. File sumber di luar folder proyek tidak terpengaruh.
5. Hentikan server dengan Ctrl+C saat antrean kosong. Bila pemrosesan terputus, pilih **Coba lagi** setelah server dimulai ulang.

Server hanya mendengarkan di 127.0.0.1. Gunakan video dari sumber tepercaya. Server tidak ditujukan untuk internet atau jaringan bersama.

## Registri pemain

Setiap unggahan memiliki satu hasil aktif. Dashboard, registri, heatmap, performa dan unduhan memakai identitas yang sama. Pada komputer baru, `Mulai.bat` juga mengambil [bobot OSNet x0.25 dalam format ONNX](https://huggingface.co/anriha/osnet_x0_25_msmt17/blob/main/osnet_x0_25_msmt17.onnx) sekali dan memeriksa SHA-256 berkas sebelum model digunakan. Untuk pemasangan offline, salin bobot itu ke `models/osnet.onnx`. Model diperlukan untuk pencocokan visual pada video baru. Seluruh perbandingan gambar dan pembacaan nomor berlangsung di komputer ini.

1. Buka [Pemain](http://127.0.0.1:8765/#players) dan pilih video. Jika pekerjaan lama belum memiliki registri, pilih **Lanjutkan proses** di Dashboard. Klip contoh bawaan tidak memiliki registri pemain.
2. **ID lapangan** memakai 1–11 untuk Tim A dan 12–22 untuk Tim B, termasuk kiper. Angka ini menunjukkan jumlah ID yang terisi dalam video. Jumlah pemain yang terlihat di setiap frame dapat lebih kecil. Persentase deteksi ber-ID dihitung dari pengamatan yang lolos penyaringan awal. Ini bukan ukuran akurasi.
3. Pilih **Tinjau potongan** lalu **Putar**. Jika pemain sudah punya ID, bandingkan cuplikan lalu pilih **Gabungkan kedua lintasan**. ID yang sudah terisi tetap dipakai saat digabung dengan potongan tinjauan. Waktu bertumpuk atau profil yang bertentangan akan ditolak. Untuk pemain baru, pilih tim, **Pemain awal** dan ID kosong. Nama dan nomor punggung bersifat opsional.
4. Untuk mengeluarkan lintasan dari statistik, ubah susunan pemain menjadi **Perlu ditinjau**. Gunakan **Pisahkan** untuk mengembalikan bagian sambungan ke daftar tinjauan. **Urungkan** membatalkan satu dari 15 perubahan terakhir, termasuk setelah halaman dimuat ulang.
5. Jika terjadi pergantian, pilih **Pengganti** dan ID pemain yang keluar. Lintasan keduanya harus terpisah waktunya. Setiap pengganti memiliki riwayat gerak, heatmap dan statistik sendiri. Pergantian memerlukan konfirmasi manual. Status pemain awal otomatis adalah perkiraan untuk klip, bukan bukti susunan saat pertandingan dimulai.
6. Simpan profil untuk memperbarui JSON dan analisis, lalu pilih **Render ulang video**. Selama label MP4 belum sesuai, unduhan video akan dinonaktifkan. ID berlaku per video.

### Cara membaca saran

- OSNet membandingkan hingga 12 cuplikan dari waktu berbeda dengan mengutamakan gambar yang tidak bertumpuk. Sistem membandingkan ciri visual rata-rata, tampilan paling mirip dari kedua arah, serta cuplikan sebelum dan sesudah jeda. Ciri yang menyimpang mendapat bobot lebih rendah atau disisihkan.
- Posisi dan arah gerak di lapangan membantu mencocokkan pemain dalam satu adegan. Untuk jeda 5–10 detik, syarat jarak dan tampilan lebih ketat. Tanpa posisi terkalibrasi, pemulihan otomatis dibatasi hingga 0,6 detik dan membutuhkan kesesuaian posisi gambar, skala dan penampilan. Algoritme Jonker–Volgenant memilih pasangan satu-ke-satu. Posisi saat pemain hilang tidak ditambahkan ke statistik.
- Di **Pemain**, pilih **ID perlu dicek**. Tekan peringatan untuk memutar cuplikan di sekitar waktu kejadian. Penyebabnya dapat berupa lintasan yang berpotongan dengan perubahan arah, lonjakan posisi, perubahan visual atau nomor, dan sambungan yang lemah atau panjang. Peringatan tidak membuktikan bahwa dua pemain tertukar. Bandingkan bagian sebelum dan sesudahnya sebelum memisahkan lintasan.
- **Skor identitas** menggabungkan kualitas lintasan (50%), konsistensi penampilan (30%), jumlah cuplikan (10%) dan sambungan terlemah (10%), dikurangi penalti peringatan. Skor ini merupakan petunjuk tinjauan. Pengukuran akurasi membutuhkan anotasi pembanding. Persentase deteksi ber-ID menggunakan jumlah pengamatan setelah penyaringan, termasuk koreksi kategori wasit.
- **Kiper** diperkirakan dari warna yang berbeda dari kedua tim dan posisi berulang di dekat gawang. Timnya perlu diperiksa. **Wasit** diperkirakan dari warna dan posisi di bagian tengah lapangan. Jumlahnya dihitung per potongan. Pilih kategori yang tepat, lalu simpan profil untuk mengoreksi hasil. Potongan wasit tidak memakai ID pemain.
- Sistem memilih kelompok awal dari pemain satu tim yang terlihat bersamaan, dengan mempertimbangkan durasi dan kualitas lintasan. ID tambahan memerlukan bukti bahwa lintasan berasal dari orang berbeda, seperti kemunculan bersamaan atau posisi yang terlalu jauh untuk dicapai selama jeda singkat. ID kosong tidak dipaksakan. Kiper dengan warna berbeda, kamera yang berpindah dan pemain yang saling menutupi masih perlu diperiksa.
- JSON menyimpan ID lapangan dalam `frames[].players[].id`. Kelompokkan statistik per `personId`, yang mengacu ke `profiles` dan dapat melebihi 22 jika ada pengganti. CSV memisahkan `person_id` dan `slot`. Potongan `unassigned` tidak masuk statistik dan tidak diberi kotak di MP4. `fragmentId` dan `sourceId` hanya melacak asal deteksi. `players.sqlite3` memuat salinan lokal registri dan tabel pemain serta potongan per revisi aktif.
- Nomor punggung dibaca dari kotak minimal 60 piksel tinggi dan 22 piksel lebar. Beberapa variasi kontras dihitung sebagai satu suara per frame. Saran membutuhkan sedikitnya tiga suara yang sama dengan rentang minimal 0,25 detik dan persetujuan 75% dari pembacaan berhasil. Nomor kabur dapat tetap kosong. Periksa langsung sebelum menyimpan.
- JSON menyertakan kategori `position`, `identityScore`, `weakestLink`, `suggestedNumber`, dan `alerts` pada profil. Frame peringatan dimulai dari nol. `reviewProfiles` memuat kelompok di luar statistik, termasuk kandidat wasit. Jumlah sambungan otomatis dihitung pada identitas yang mempunyai ID lapangan.
- Untuk pekerjaan baru, `data/<id>/hasil/<revisi>/` menyimpan satu pasangan `tracking.mp4` dan `tracking.json`, foto cuplikan, registri dan riwayat koreksi. Data perantara disimpan sebagai cache lokal agar koreksi tidak perlu menjalankan ulang YOLO. Berkas pekerjaan lama tetap berada di lokasi semula. **Perbarui analisis** setelah perubahan kalibrasi membuat registri baru karena nomor ID bisa berubah. Registri sebelumnya tetap tersimpan dalam arsip lokal.

## Analisis lokal

1. Aplikasi mendeteksi orang, menghubungkan lintasan, mengelompokkan jersey, memperkirakan posisi dan mencocokkan identitas. Setelah itu FFmpeg merender video hasil sekali. Status **Selesai** berarti video dan JSON terbaru sudah tersedia.
2. Buka [Lapangan](http://127.0.0.1:8765/#lapangan). Heatmap menjadi tampilan awal. Aplikasi mencari kedua garis tepi, garis tengah, dan lingkaran tengah di lapangan hijau. Kamera bergerak dikoreksi menggunakan optical flow. Jika acuan sudah tersimpan, aplikasi menggunakannya kembali. Ukuran awal 105 × 68 m adalah asumsi. Periksa ukuran dan kesesuaian garis putus-putus di beberapa bagian video, khususnya saat zoom atau kamera beralih. Selisih piksel pada titik otomatis hanya mengukur kecocokan proyeksi dengan titik yang dihasilkan algoritme.
3. Jika marka tidak dikenali, ikuti panduan pemetaan lapangan untuk menambahkan acuan dan koreksi kamera. Setelah mengubah kalibrasi, pilih **Perbarui analisis** agar penyaringan dan penyambungan ID ikut diperbarui. Tanpa acuan, heatmap berbasis gambar di Analisis tetap tersedia. Posisi dalam meter dan kecepatan memerlukan acuan.
4. Di [Analisis](http://127.0.0.1:8765/#analisis) atau [Performa](http://127.0.0.1:8765/#performa), pilih ID dan lihat tim, ID asal dan skor kualitas. Gunakan filter tim di tabel visibilitas. Biru muda untuk Tim A, kuning untuk Tim B, dan ungu untuk tim yang belum pasti. Label A/B berlaku per klip. Skor 0–100 menggabungkan keyakinan rata-rata deteksi (45%), proporsi frame terlihat antara awal dan akhir lintasan (35%), serta durasi terlihat hingga tiga detik (20%). Skor tidak menjamin identitas pemain.

Aplikasi menyaring lintasan yang kurang dari 55% posisi terpetakannya berada di dalam lapangan, serta lintasan yang lebih pendek dari sekitar 0,24 detik. Dua kelompok warna jersey dominan diperkirakan dari bagian atas badan. Kandidat wasit ditandai dari warna yang jauh dari kedua kelompok dan posisi yang jauh dari gawang. Bayangan, kiper, seragam serupa, serta ID yang tertukar bisa menyebabkan kesalahan. Periksa rekaman sumber jika pemain yang dicari tidak terlihat.

Penyaringan awal mempertimbangkan tim, warna, jarak dan jeda hingga 1,8 detik. Pencocokan visual kemudian menghubungkan potongan yang memenuhi syarat. Satu pemain dapat memiliki beberapa potongan lintasan. JSON hasil mencatat `profiles` berisi ID asal, tim, skor dan jumlah frame, `excluded` untuk alasan penyaringan, serta `sourceId` pada setiap deteksi.

## Performa pemain

1. Buka [Performa](http://127.0.0.1:8765/#performa) dan pilih video. Klip contoh sudah dikalibrasi. Untuk video sendiri, selesaikan tracking dan kalibrasi di **Lapangan** terlebih dahulu, lalu klik **Lihat performa**.
2. Pilih ID di atas video, klik pemain di gambar, atau gunakan tabel **Visibilitas pemain**. Geser **Rentang analisis** untuk menghitung ulang jarak tempuh, kecepatan rata-rata, kecepatan puncak, dan jumlah sprint pada bagian yang dipilih.
3. Klik atau geser pada grafik untuk memeriksa video. **Lihat puncak** membawa pemutar ke interval tercepat. Garis oranye menunjukkan ambang kecepatan. Arsiran oranye menandai sprint yang memenuhi durasi minimum.
4. Pengaturan awal sprint adalah kecepatan minimal 25 km/jam selama 0,5 detik berturut-turut. Sesuaikan keduanya dengan kebutuhan analisis, lalu klik **Terapkan**. **Lihat sprint** menuju awal kejadian. **Atur ulang** mengembalikan pengaturan awal. Pengaturan berlaku selama halaman terbuka.
5. **Unduh CSV performa** menyimpan satu baris per interval terukur, termasuk waktu, indeks frame awal berbasis nol, segmen, kecepatan, jarak interval, jarak kumulatif dan nomor sprint jika ada. **CSV sprint** menyimpan waktu mulai dan selesai, durasi, jarak, kecepatan puncak dan waktu puncak per kejadian. Kedua file mencatat ID serta pengaturan sprint. Waktu dalam detik sejak awal video, jarak dalam meter dan kecepatan dalam km/jam.

Untuk mencoba, pilih ID 1 pada klip contoh dan gunakan seluruh klip. Hasilnya sekitar 26,02 m dengan puncak 21,80 km/jam dan nol sprint pada pengaturan awal. Turunkan ambang ke 15 km/jam untuk melihat satu kejadian dari detik 2,60 hingga 5,32. Angka ini berguna untuk menguji aplikasi. Akurasi fisik klip belum diverifikasi dengan pengukuran lapangan.

### Cara membaca estimasi

Browser menghitung performa dari hasil tracking dan kalibrasi yang sudah ada di komputer. Tidak perlu menjalankan ulang YOLO. Modul `kinematics.js` dapat digunakan kembali oleh frontend React melalui fungsi `estimate`, `sprints`, dan `atFrame`.

- Aplikasi memperkirakan kecepatan dari kemiringan regresi linear posisi X dan Y dalam jendela sekitar 0,5 detik. Jendela digeser ke dalam saat mendekati ujung segmen. Penghalusan meredam getaran deteksi dan dapat meratakan puncak sesaat atau mengurangi jarak saat berbelok tajam.
- Jarak adalah penjumlahan kecepatan dalam m/detik dikalikan durasi setiap interval. Kecepatan rata-rata menggunakan waktu terukur, termasuk saat diam. Sebanyak 200 frame berurutan pada 25 FPS menghasilkan 199 interval atau 7,96 detik. Tanda pisah pada pembacaan langsung berarti tidak ada interval terukur yang dimulai di frame tersebut.
- Deteksi hilang, posisi di luar lapangan, perpindahan segmen kamera dan lompatan lebih dari `0,8 + 12,5 / FPS` meter antarframe memutus lintasan. Segmen di bawah 0,5 detik dilewati. Kecepatan di bawah 0,5 km/jam dihitung nol dan di atas 45 km/jam dilewati. Ini adalah pilihan filter aplikasi yang bisa memengaruhi hasil.
- Periksa ID dan kesesuaian garis kalibrasi sepanjang video. Kesalahan ID, ukuran lapangan, pergerakan kamera, gerak lambat dan perubahan kecepatan rekaman dapat mengubah estimasi. Jarak hanya mencakup waktu terukur dari ID yang dipilih.

## Pemetaan lapangan

Klik [Lapangan](http://127.0.0.1:8765/#lapangan) dan pilih hasil tracking yang sudah selesai. Video contoh dilengkapi tiga frame acuan dan koreksi gerakan kamera. Panjang 105 m dan lebar 68 m adalah asumsi untuk contoh. Masukkan ukuran sebenarnya untuk pertandingan sendiri.

1. Jeda pada gambar yang memperlihatkan beberapa marka. Gunakan tombol **−** dan **+** untuk bergeser satu frame. Pilih **Tandai acuan**.
2. Masukkan ukuran lapangan. Klik perpotongan garis pada video, lalu klik lokasi yang sama di denah. Titik kuning membantu memilih marka. Gunakan minimal empat pasangan yang tersebar di kedua arah, misalnya keempat sudut kotak penalti jika terlihat. Hindari titik segaris. Gunakan enam atau lebih jika memungkinkan. **Urungkan** membatalkan pilihan terakhir.
3. Klik **Simpan kalibrasi**. Periksa apakah garis putus-putus mengikuti garis asli, terutama pada bagian yang belum ditandai. Untuk lebih dari empat titik, label piksel menampilkan galat RMS pada titik yang dipakai untuk menghitung homography. Galat kecil di titik tersebut belum menjamin akurasi di seluruh lapangan.
4. Untuk kamera tetap, satu acuan cukup. Untuk kamera bergerak, pilih **Ikuti kamera** dan tambahkan acuan di waktu lain jika garis bergeser. Tanpa koreksi otomatis, aplikasi menginterpolasi dua acuan terdekat dan mempertahankan acuan terdekat di luar rentang keduanya. Gunakan **Sudut kamera baru** ketika ada pergantian gambar agar lintasan tidak tersambung lintas sudut. Jika segmen belum memiliki acuan, tandai salah satu frame di dalamnya.
5. Klik pemain di video atau denah, atau pilih ID. Gunakan **Lintasan**, **Heatmap**, dan **Rentang analisis**. X bertambah ke kanan dan Y ke bawah dari sudut kiri atas denah. **Simpan PNG** menyimpan peta ID terpilih. **Unduh CSV** memuat indeks frame berbasis nol, detik, ID, X/Y dalam meter, skor deteksi, nomor segmen dan ukuran lapangan. Nomor frame di antarmuka dimulai dari satu.

Posisi adalah estimasi proyeksi titik kaki ke bidang datar lapangan. Dimensi, ketepatan acuan, distorsi lensa, pergeseran kamera, dan kesalahan tracking memengaruhi hasil. Aplikasi melewati posisi di luar denah atau tanpa acuan.

Semua perhitungan pemetaan berlangsung lokal. NumPy menghitung homography dari pasangan titik dengan DLT ternormalisasi. OpenCV melacak fitur latar di luar kotak orang dengan optical flow Lucas–Kanade, memeriksa arah balik dan memperkirakan perubahan affine dengan RANSAC. Jika fitur tidak cukup stabil, aplikasi memulai segmen baru. Kondisi ini juga bisa terjadi tanpa perpindahan sudut kamera. Acuan manual mengoreksi pergeseran yang terkumpul. Perubahan disimpan di `data/<id>/calibration.json` dan hasil estimasi kamera di `data/<id>/camera.json`. Video dan JSON tracking asli tetap utuh.

Jalankan `.venv\Scripts\python.exe -m unittest discover -s tests -v` dan `node --test tests/geometry.test.cjs tests/motion.test.cjs tests/kinematics.test.cjs` untuk menguji proyeksi, pergeseran dan zoom kamera, segmen, data tracking serta perhitungan performa secara offline.

## Analisis pergerakan

1. Klik **Analisis gerak** di hasil yang sudah selesai, atau buka [tab Analisis](http://127.0.0.1:8765/#analisis) dan pilih video. Klip bertanda **Contoh** dapat langsung dicoba.
2. Pilih ID dari daftar, klik pemain di video, atau cari ID di tabel **Visibilitas pemain**. ID awal dipilih berdasarkan jumlah frame terdeteksi terbanyak. Nomor ID berlaku di satu klip dan bisa berubah ketika orang keluar dari gambar atau tertutup.
3. Geser kedua batas **Rentang analisis** untuk memeriksa bagian tertentu. Pemutar, ringkasan, tabel dan ekspor mengikuti rentang itu. Klik waktu pertama atau terakhir terlihat untuk melompat ke frame terkait. **Seluruh video** mengembalikan rentang awal.
4. **Heatmap** menghitung frekuensi posisi kaki dan menghaluskannya dengan kernel Gaussian. Merah menunjukkan konsentrasi tertinggi untuk ID dan rentang yang dipilih. Intensitas dihitung ulang untuk setiap pilihan. **Lintasan** menandai awal segmen dengan biru dan akhir dengan oranye. Deteksi yang terputus tidak dihubungkan.
5. **Simpan PNG** menyimpan peta dengan latar frame yang sedang ditampilkan. **Unduh CSV pemain** menghasilkan satu baris per frame terdeteksi dengan indeks frame, waktu dalam detik, ID, koordinat kaki dalam piksel, skor deteksi, dan nomor segmen.

Posisi kaki diperkirakan dari tengah sisi bawah bounding box. Tab Analisis menggunakan piksel gambar video, termasuk efek pergeseran dan zoom kamera. Untuk koordinat dalam meter, buka tab Lapangan. Waktu terlihat dihitung dari jumlah frame yang memuat ID dibagi FPS. Cakupan adalah persentase frame yang memuat ID selama rentang pilihan. Skor deteksi menunjukkan keyakinan model terhadap deteksi orang, bukan kualitas permainan atau kepastian identitas.

Analisis berjalan di browser lokal menggunakan JSON yang sudah tersedia. Web Worker membaca format keluaran `pipeline.py` secara bertahap, satu frame per baris. Analisis tidak menjalankan ulang YOLO dan tidak memerlukan layanan cloud, API berbayar, atau dependensi tambahan. Untuk pengujian opsional, gunakan `node --test tests/motion.test.cjs` dengan Node.js 20 atau lebih baru.

## Pipeline dan batasan

- [YOLO11n ONNX](https://huggingface.co/mobilint/YOLO11n/blob/main/yolo11n.onnx) dijalankan di CPU dengan ONNX Runtime. Model COCO kelas person juga dapat mendeteksi wasit dan penonton. Pemain yang kecil atau tertutup bisa terlewat.
- `bytetrack.py` mengimplementasikan [ByteTrack](https://arxiv.org/abs/2110.06864) dengan filter Kalman, pencocokan IoU dan dua tahap asosiasi deteksi. ID hanya berlaku dalam klip, bisa berganti saat oklusi atau pergantian kamera, dan tidak mewakili nomor punggung. Warna kotak mengikuti perkiraan tim.
- FFmpeg membaca video pada FPS rata-rata dan mengodekan MP4 H.264 beserta audio AAC bila tersedia. Jejak menunjukkan posisi kaki pada gambar selama sekitar 1,25 detik, termasuk pergeseran kamera. Persentase keseluruhan memakai bobot tahap dan jumlah frame, bukan estimasi waktu tersisa.
- Klip contoh merupakan potongan delapan detik yang dipangkas dari [08fd33_4.mp4](https://github.com/Am-bot-coder/football-analysis-yolo/blob/main/input_videos/08fd33_4.mp4) untuk pengujian lokal. Aset contoh terpisah dari riwayat pengguna.
- Antarmuka dan grafik memuat Plus Jakarta Sans langsung dari `pitchtrack/dist/plus-jakarta-sans.ttf`. Label video hasil render memakai Inter. Lisensi kedua font tersedia di `pitchtrack/dist/OFL-PlusJakartaSans.txt` dan `pitchtrack/dist/OFL.txt`.

## Integrasi React

Dashboard saat ini berupa HTML, CSS, dan JavaScript tanpa build di `pitchtrack/dist`. Frontend React dapat dibangun ke folder itu dengan mempertahankan font dan folder sample, atau memakai proxy development same-origin ke FastAPI. Kontrak OpenAPI tersedia di [openapi.json](http://127.0.0.1:8765/openapi.json). Sertakan header `X-PitchTrack: 1` pada POST dan DELETE. Jika memakai proxy, teruskan Host dan Origin lokal yang diterima server.

| Metode dan rute | Kegunaan |
| --- | --- |
| GET /api/jobs | Riwayat terbaru dahulu. Poll setiap 1–2 detik untuk status, progress, stage, current, frames dan times. |
| POST /api/jobs?name=nama.mp4 | Body biner mentah dari File. Mengembalikan pekerjaan baru dan HTTP 202. |
| GET /api/jobs/{id}/{asset} | original, poster, preview bila tersedia, cover, video atau json. Semua klien memakai hasil terkini. Tambahkan ?download=true untuk unduhan. |
| GET /api/players/{id} | Registri, revision, stats, potongan lintasan, saran dan status canUndo. Entri dengan slot kosong menunggu tinjauan. |
| GET /api/players/{id}/photo/{member} | Foto lokal untuk satu potongan lintasan. |
| GET /api/players/{id}/fragment/{member}?rev={revision} | Kotak pemain per frame untuk memutar cuplikan lokal. |
| POST /api/players/{id} | Kirim revision, id, dan op berupa profile (name, number, team, role, slot, position), merge (other), split (member), atau undo. Kategori position mendukung field, goalkeeper, referee, unknown. Perubahan dengan revision lama ditolak. |
| POST /api/players/{id}/run | Buat registri atau render hasil setelah perubahan. Pantau result.busy, progress dan result.rendered di GET /api/jobs. |
| POST /api/jobs/{id}/refine | Perbarui pemetaan dan registri dari cache pengamatan lokal. |
| POST /api/jobs/{id}/retry | Memproses kembali pekerjaan gagal. |
| DELETE /api/jobs/{id} | Menghapus berkas lokal pekerjaan selesai atau gagal. |
| GET /api/pitch/{id} | Dimensi, acuan beserta matriks homography, status, dan sampel gerak kamera. |
| POST /api/pitch/{id} | Simpan length, width, useCamera dan anchors. Tiap acuan memuat frame, cut dan points berbentuk [u, v, x, y] ternormalisasi 0–1 dalam video dan denah. |
| POST /api/pitch/{id}/camera | Mulai estimasi kamera di CPU lokal. |
| GET /api/pitch/{id}/camera | Progres dan status estimasi kamera. |

Status dapat berupa queued, running, pending, done atau error. Tahap 1 berarti deteksi, 2 tracking, 3 pencocokan pemain, 4 render dan 5 selesai. `result.available` menandakan JSON siap, `result.rendered` menandakan video sesuai dengan `result.revision`. Gunakan parameter `rev` untuk memastikan revisi masih sesuai. JSON hasil menyimpan metadata video dan array frames. Setiap frame berisi indeks mulai dari nol, waktu dalam detik, dan daftar players dengan id, bbox [kiri, atas, kanan, bawah] dalam piksel, serta confidence.

