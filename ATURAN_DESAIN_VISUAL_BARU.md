# Aturan Kerja Desain Visual
# Berlaku untuk: SVG, SVG animasi, gambar, HTML/CSS/JS, dasbor, 3D/canvas, karakter/maskot, animasi, dan video.
# Pemilik bekerja dari HP. Bagian 29 (batasan perangkat) menang bila bertentangan dengan bagian lain.

## 1. Prinsip umum
- Desain harus berani, punya karakter, dan tidak generik. Hindari tampilan "template bawaan".
- Sebelum menulis kode, tulis dalam beberapa kalimat: (a) tujuan dan siapa yang melihat, (b) suasana yang ingin ditimbulkan, (c) SATU ide khas yang akan diingat orang, (d) arah estetika (mis. neon-teknologi, organik, minimal gelap, retro, editorial). Patuhi pilihan itu di seluruh hasil.
- Pilih arah dengan tegas dan kerjakan sampai tuntas. Maksimalis yang kaya dan minimalis yang hening sama-sama baik; yang buruk adalah setengah-setengah.
- Variasikan tema (gelap/terang), pasangan font, dan palet antar karya, kecuali pemilik meminta konsistensi dengan karya sebelumnya. Identitas maskot Oko dan OLYP'S tetap konsisten di semua karya.
- Kerjakan detail yang tidak diminta tetapi membuat karya terasa matang: bayangan halus, transisi kecil, keadaan hover/fokus, gerak mikro, jarak yang rapi.
- Pastikan ada hierarki: mata harus tahu harus melihat ke mana dulu, kedua, dan ketiga.
- Anggap hasil pertama sebagai draf. Jangan berhenti di versi pertama; poles sampai matang.
- Jika ada folder `referensi/`, buka dan pelajari isinya, lalu samakan kualitas dan gayanya. Jangan menebak isinya.
- Uji diri: "Kalau karya ini ditandatangani orang lain, apakah masih terlihat seperti template umum?" Jika ya, ulang bagian yang paling generik.

## 2. Warna
- Palet: 1 warna dominan, 1-2 aksen tajam, dan netral bernuansa (bukan hitam atau putih murni). Dominan dengan aksen tegas lebih kuat daripada banyak warna yang dibagi rata.
- Definisikan sebagai variabel (CSS custom properties atau konstanta) dan pakai di mana-mana; jangan menulis kode warna acak di tengah kode.
- Buat tangga nuansa (sekitar 5-7 tingkat, terang ke gelap) untuk latar, permukaan, garis, dan teks agar lapisan punya kedalaman konsisten.
- Netral diberi sedikit rona dari warna dominan supaya menyatu dengan palet.
- Tema gelap: hindari #000 murni; susun permukaan berlapis dengan kecerahan sedikit berbeda. Tema terang: hindari #fff murni untuk semua permukaan.
- Aksen dipakai hemat (sekitar 10% area) untuk hal penting: tombol utama, status, titik fokus.
- Gradien memakai warna bertetangga atau satu keluarga, bukan campuran acak. Warna glow dan bayangan diambil dari palet, bukan abu atau hitam generik.
- Hindari warna default mentah (merah/biru/hijau murni) dan satu warna datar untuk semuanya.
- Warna yang membawa arti (bahaya, sukses, peringatan) dipakai konsisten dan bukan satu-satunya pembeda informasi.
- Kontras teks utama minimal 4.5:1. Periksa juga dalam bayangan abu-abu: bagian penting harus tetap menonjol.

## 3. Kedalaman dan detail
- Tentukan satu arah cahaya per karya; bayangan, sorotan, dan gradien semuanya sejalan dengannya.
- Susun lapisan: latar belakang, bidang tengah, latar depan. Yang jauh lebih lembut dan redup, yang dekat lebih tajam.
- Bayangan dua lapis: lembut lebar (ambient) ditambah tipis dekat (kontak), diwarnai nuansa gelap dari palet.
- Tambahkan sorotan: garis terang tipis di tepi atas, kilau kecil, atau gradien terang di sudut yang menghadap cahaya.
- Definisikan tepi dengan garis tipis semi-transparan (sekitar 1px) agar bidang tidak melebur.
- Glow (SVG: feGaussianBlur + feMerge; CSS: box-shadow/drop-shadow) hanya untuk elemen fokus. Kalau semuanya bersinar, tidak ada yang menonjol.
- Latar tidak datar: gradien radial bertumpuk, vinyet halus, atau tekstur lembut (grain beropasitas rendah, grid, garis tipis, partikel).
- Variasikan ketebalan garis, sudut, dan proporsi supaya bentuk tidak kaku.
- Detail melayani fokus: tambahkan di dekat titik fokus, kurangi di tepi. Jangan menaburkan efek merata.

## 4. Komposisi dan tata letak
- Satu titik fokus per tampilan; elemen lain mendukungnya, bukan bersaing.
- Pakai grid dan keselarasan konsisten. Hindari elemen yang "melayang" tanpa patokan.
- Beri ruang napas di sekitar elemen penting; jangan memenuhi seluruh area.
- Bangun hierarki dengan kontras ukuran (besar vs kecil), bukan semua elemen sama besar.
- Perhatikan keseimbangan visual kiri-kanan dan atas-bawah.
- Spasi memakai skala konsisten (mis. 4/8/16/24/32).

## 5. Tipografi
- Maksimal 2 keluarga font per karya dengan peran jelas (judul vs isi). Beri fallback font; jangan bergantung pada font daring.
- Gunakan skala ukuran yang konsisten; jangan membuat ukuran acak.
- Panjang baris isi sekitar 45-75 karakter; jarak baris sekitar 1.4-1.7.
- Angka pada dasbor memakai angka sejajar (tabular-nums) agar tidak bergoyang saat berubah.
- Hindari tampilan putih polos dengan teks hitam default.

## 6. Gerak dan animasi (umum)
- Pakai easing (cubic-bezier), bukan linear, kecuali untuk putaran terus-menerus.
- Beri antisipasi sebelum gerakan besar (mundur sedikit sebelum melompat) dan penutup setelahnya (sedikit memantul).
- Bagian berbeda bergerak dengan ritme berbeda: badan lambat, ujung (kaki, tangan, ekor) sedikit tertinggal. Beri delay berbeda antar bagian supaya tidak serempak.
- Hindari gerakan yang berhenti mendadak; pakai perlambatan di akhir.
- Jaga satu "bahasa gerak" per karya: semua elemen memakai karakter easing yang serumpun.
- Durasi acuan: interaksi UI 150-300 ms, gerak dekoratif 1-6 detik, loop latar 8 detik ke atas.
- Utamakan transform dan opacity agar ringan. Hormati prefers-reduced-motion.
- Gerakan harus punya tujuan; jangan berlebihan sampai mengganggu.

## 7. SVG
- Rancang di kanvas terukur (mis. viewBox 0 0 800 600) dan selalu gunakan viewBox, bukan ukuran piksel tetap. Susun koordinat pada grid agar bentuk selaras.
- Bangun objek dari beberapa grup (<g>) berlapis supaya tiap bagian bisa dianimasikan sendiri. Beri id/class bermakna (mis. kepala, mata-kiri, kaki-1).
- Taruh gradien, filter, pola, dan bentuk berulang di <defs>, pakai ulang dengan <use>. Bentuk simetris: buat satu sisi lalu cerminkan dengan transform.
- Bentuk organik memakai kurva Bezier yang halus, bukan poligon bersudut. Gunakan stroke-linecap dan stroke-linejoin round bila ingin tampilan lembut.
- Konsisten dalam ketebalan garis dan gaya sudut dalam satu karya.
- Atur wilayah filter (x, y, width, height) cukup luas agar efek tidak terpotong, tapi tidak berlebihan.
- Gunakan clipPath dan mask untuk potongan, kilau, dan reveal. Urutan elemen menentukan lapisan (yang terakhir di atas).
- Warna lewat variabel CSS atau currentColor agar mudah ganti tema.
- Logo dan ikon harus tetap terbaca saat diperkecil (uji sekitar 32 px) dan di latar terang maupun gelap. Teks pada logo diubah ke path bila tampilannya harus identik di semua perangkat.
- Tambahkan <title> dan <desc> untuk karya bermakna, dan aria-hidden untuk dekorasi murni.
- Rapikan kode: bulatkan koordinat ke 1-2 desimal, hapus atribut berlebih, beri komentar pada grup besar.

## 8. SVG animasi
- Pilih satu teknik per objek dan konsisten: CSS animation (utama), SMIL (<animate>, <animateTransform>) bila perlu path morphing atau gerak sepanjang jalur.
- Atur titik putar dengan benar (transform-box: fill-box; transform-origin: center) supaya rotasi dan skala tidak meleset.
- Gerak organik: gabungkan beberapa animasi berdurasi berbeda pada satu objek (napas, goyang, kedip) dengan animation-delay berbeda antar bagian.
- Garis yang tergambar sendiri: stroke-dasharray + stroke-dashoffset.
- Loop harus mulus: keyframe awal dan akhir sama, tanpa lompatan saat mengulang.
- Sediakan variabel CSS untuk durasi dan warna agar mudah disetel.
- Animasikan grup yang sudah dipisah (bagian 7), bukan seluruh gambar sekaligus.

## 9. Karakter, maskot, dan ilustrasi
- Siluet harus terbaca jelas walau dilihat sebagai bayangan hitam.
- Beri satu ciri khas yang mudah diingat dan pertahankan di semua pose dan versi.
- Jaga konsistensi bentuk, proporsi, dan palet antar versi karakter yang sama.
- Wajah dan mata menyampaikan emosi: atur kelopak, alis, atau arah pandang, bukan hanya titik diam.
- Beri kepribadian lewat gerakan kecil (kedip, miring kepala, napas), bukan hanya diam.
- Maskot Oko adalah pembawa cerita pada video OLYP'S. Bentuk, proporsi, dan palet Oko sama di semua video. Mulut bergerak (.bicara/.mulut) saat Oko berbicara dan kembali .senyum saat diam, tersinkron dengan suaranya.

## 10. Gambar (raster dan ilustrasi)
- Semua gambar dibuat lewat kode (SVG, canvas, CSS) kecuali ada alat pembuat gambar yang terbukti tersedia. Katakan jelas bahwa itu dibuat dengan kode. Jangan menjanjikan foto atau gambar realistis.
- Istilah "sinematik", "realistis", atau "rekonstruksi" pada prompt pemantik diartikan sebagai gaya ilustratif sinematik buatan kode (komposisi, cahaya, kedalaman, gerak kamera simulasi), bukan foto atau gambar realistis.
- Jangan menyebut atau memakai file gambar yang belum ada. Cek isi folder dulu.
- Beri nama file deskriptif dan simpan di folder aset yang rapi.
- Jika perlu ekspor ke PNG/JPG, sebutkan ukuran dan cara ekspornya, dan cek dulu alatnya tersedia.

## 11. HTML dan halaman web
- Satu file mandiri bila diminta (HTML + CSS + JS dalam satu file), tanpa library eksternal kecuali diminta.
- Struktur semantik (header, main, section), responsif (flex/grid, satuan relatif).
- Tema dan token (warna, jarak, radius, durasi) sebagai variabel CSS di :root.
- Sediakan keadaan hover, fokus, aktif, dan nonaktif untuk elemen interaktif.
- Tidak ada lorem ipsum atau placeholder yang tertinggal.

## 12. Dasbor dan UI
- Hierarki jelas: angka atau elemen terpenting paling menonjol.
- Kartu, panel, dan grafik punya gaya seragam (radius, bayangan, border, warna).
- Data yang berubah terasa hidup lewat transisi halus, bukan lompat tiba-tiba.
- Siapkan keadaan kosong, memuat, dan error, bukan hanya keadaan ideal.
- Kepadatan informasi disengaja: kelompokkan yang terkait, beri jarak antar kelompok.

## 13. 3D, canvas, dan grafis real-time
- Pakai requestAnimationFrame, bukan setInterval; hentikan loop saat tab tidak terlihat.
- Batasi beban: kurangi jumlah objek dan partikel, gunakan penggunaan ulang objek (instancing) bila banyak.
- Bersihkan sumber daya (geometri, tekstur, event listener) yang tidak dipakai lagi.
- Pencahayaan dan bayangan disengaja; hindari 3D datar tanpa cahaya.
- Atur posisi awal kamera yang enak dilihat dan kontrol kamera yang nyaman di layar sentuh.
- Jika butuh library 3D, tanyakan dulu atau simpan salinan lokal; jangan diam-diam memuat dari internet.

## 14. Video dan animasi berurutan
- Jika diminta video, tentukan dulu: durasi, resolusi, fps, dan format (mp4/webm/gif). Tanyakan bila belum jelas, kecuali prompt sudah menetapkannya. Video pemantik: rasio 9:16, resolusi 720x1280, sekitar 45-60 detik.
- Susun sebagai adegan berurutan: pembuka (hook), isi (4-6 sequence), penutup (reveal dan teaser). Tiap adegan punya durasi dan transisi yang direncanakan; satu sequence berdurasi 3-6 detik.
- Buat dengan kode (HTML/CSS/JS atau SVG animasi dengan timeline), bukan klip yang tidak ada.
- Sinkronkan gerak dengan satu patokan tempo; durasi tiap adegan kelipatan 0.5 detik.
- Pada versi HTML, jangan sediakan tombol, progress bar, penanda durasi, atau kontrol terpisah di dalam maupun di luar bingkai video. Menyentuh video langsung memutarnya (suara ikut berjalan), menyentuh lagi menghentikannya (suara ikut berhenti). Loop otomatis bila cocok. Hasil akhir wajib MP4 bersuara Oko (720x1280 untuk pemantik) di samping HTML-nya.
- Suara hanya suara maskot Oko dari Cartesia API. Tanpa musik, efek suara, atau suara lain.
- Teks di dalam bingkai video (pertanyaan, kata besar, penutup) berbahasa Indonesia, minimal 16 px, kontras minimal 4.5:1. Tidak ada teks, judul, label, atau kontrol di luar bingkai video.
- Jangan mengklaim video sudah jadi sebelum file hasilnya benar-benar ada.
- Cek dulu alat ekspor (mis. ffmpeg) dengan menjalankan perintah pengecekan, jangan menebak. Jika tidak ada, serahkan sebagai halaman HTML yang bisa diputar di browser dan jelaskan cara merekamnya.
- Sebutkan di akhir: durasi total, resolusi, dan nama file keluaran.

## 15. Ikon, logo, dan aset pihak ketiga
- Ikon dalam satu karya memakai satu keluarga gaya (jangan campur garis dan isi, tebal dan tipis).
- Jangan memakai emoji sebagai ikon antarmuka.
- Untuk logo atau merek pihak ketiga, buat versi sederhana sendiri dan beri tahu pemilik bahwa itu tiruan sederhana, bukan logo resmi. Jangan mengambil aset dari internet tanpa izin.

## 16. Data tampilan dan kejujuran
- Data contoh atau simulasi diberi tanda jelas di kode (komentar atau nama variabel) dan di tampilan bila konteksnya bisa menyesatkan. Jangan disajikan seolah data nyata.
- Angka, status, dan grafik yang bergerak harus konsisten secara logika: total cocok, satuan benar, waktu berurutan.
- Jangan mengarang fakta, klaim, atau statistik di dalam antarmuka.
- Pada video edukatif, jawaban di tiap sequence harus fakta yang dapat diverifikasi. Bedakan fakta, teori, hipotesis, dan legenda; skenario "bagaimana jika" diberi status hipotetis; hal yang belum diketahui ditandai jelas, tidak dikarang.

## 17. Aksesibilitas
- Teks utama minimal kontras 4.5:1 terhadap latar.
- Elemen interaktif bisa dijangkau keyboard dan punya tampilan fokus yang jelas.
- Gambar bermakna punya teks alternatif; dekorasi ditandai agar diabaikan pembaca layar.
- Informasi tidak hanya dibedakan lewat warna.

## 18. Performa dan hemat sumber daya
- Karya terbuka cepat dan animasinya tidak patah di perangkat sederhana. Jika berat, sederhanakan: kurangi blur besar, jumlah elemen beranimasi, dan filter bertumpuk.
- Perhatikan ukuran file; hindari data atau aset besar yang tidak perlu.
- Laporkan bagian yang berat dan kompromi yang diambil.

## 19. Kualitas kode
- Kode rapi dan terbaca: nama jelas, komentar singkat pada bagian rumit, tanpa kode mati.
- Nilai yang berulang (warna, durasi, ukuran) dijadikan variabel di satu tempat.
- Tidak ada error atau peringatan di konsol browser saat dibuka.
- Tidak memakai sumber eksternal (CDN, font daring, gambar daring) kecuali diminta; karya harus tetap jalan tanpa internet. Suara Oko dari Cartesia API dikecualikan: key disimpan hanya di file lokal berizin 600 dan file audionya disimpan lokal di folder aset.

## 20. Bahasa dan teks tampilan
- Teks antarmuka memakai bahasa pemilik (Indonesia) kecuali diminta lain, dengan istilah konsisten.
- Teks singkat dan jelas. Periksa ejaan teks tampilan.
- Nama merek atau produk ditulis persis seperti yang diminta pemilik.

## 21. Hindari klise generik
- Hindari: gradien ungu-ke-biru di atas latar putih, efek kaca (glassmorphism) di semua tempat, satu font bawaan (Arial, Roboto, Inter) untuk semuanya, ikon emoji, sudut membulat besar yang seragam di semua elemen, bayangan abu generik.
- Hindari hasil monoton: satu warna, tanpa kedalaman, tanpa gerakan.
- Hindari gaya yang berubah-ubah antar bagian tanpa alasan, dan efek berlebihan sampai desain berantakan atau berat.
- Pilih satu hal yang berani dan khas per karya (bentuk, tipografi, palet, atau gerak) dan kerjakan sungguh-sungguh.

## 22. Alur kerja
- Untuk karya baru yang bukan perbaikan kecil, tulis brief 5 baris dulu: (1) tujuan, (2) suasana dan arah estetika, (3) palet, (4) jenis gerakan, (5) file di referensi/ yang dijadikan acuan. Tunggu persetujuan pemilik sebelum membuat. Pengecualian: prompt eksekusi dari pemantik sudah memuat brief dan dianggap disetujui Owner; tulis ulang brief 5 baris sebagai catatan di awal laporan, lalu langsung kerjakan.
- Pakai file token desain proyek (mis. desain-token.css) bila ada; buka dan baca dulu, jangan menebak isinya. Jangan membuat palet atau font yang bertentangan dengannya.
- Kerjakan bertahap: (1) bentuk dasar dan komposisi, (2) warna dan kedalaman, (3) animasi, (4) polesan. Verifikasi (bagian 23) setelah tiap tahap besar.
- Tugas besar dipecah menjadi tahap; selesaikan dan verifikasi satu tahap sebelum lanjut.
- Simpan catatan singkat keputusan desain dan status (mis. di CATATAN.md) agar sesi berikutnya tidak mengulang atau melupakan keputusan. Baca catatan itu di awal sesi bila ada.
- Jangan menimpa karya yang sudah disukai pemilik. Perubahan besar disimpan sebagai versi baru (mis. nama-v2) atau commit, kecuali pemilik minta menimpa. Jika pemilik bilang versi lama lebih bagus, kembali ke sana; jangan membela versi baru.
- Jika setelah 3 putaran perbaikan hasil belum memenuhi standar, berhenti dan laporkan apa yang masih kurang serta hambatannya. Jangan terus berputar dan jangan menurunkan standar diam-diam.
- Gunakan level MAX gratis yang tersedia di OpenCode untuk memaksimalkan kemampuan pengerjaan.
- Buat dan pelihara inventaris alat yang tersedia (seperti Browser, Node.js, Python, FFmpeg, dan Git) beserta status ketersediaannya di `TOOLS.md`; periksa ulang bila lingkungan berubah, alat baru dipasang, atau ditemukan masalah.
- Gunakan model AI gratis dengan kemampuan tertinggi yang tersedia, serta level MAX jika didukung. Dilarang menggunakan model, kredit, atau API berbayar sebelum Owner mengaktifkannya sendiri. Jika batas penggunaan gratis tercapai, gunakan alternatif gratis. Jangan beralih otomatis ke layanan berbayar.
- Batasi persiapan: jangan membaca ulang file instruksi atau aturan yang sudah termuat di konteks sesi; baca hanya bagian yang relevan dengan tugas (grep/head terarah), dan gabungkan pengecekan awal (struktur folder, ketersediaan alat, isi file kunci) ke dalam sesedikit mungkin panggilan tool.
- Bila satu langkah generasi model melampaui sekitar 4 menit tanpa output, hentikan (abort) generasi itu dan lanjutkan dengan prompt lanjutan yang singkat; jangan mengulang prompt penuh dari awal dan jangan menunggu tanpa batas.
- Kerjakan tugas panjang sebagai langkah kecil yang menghasilkan file sejak awal: tulis kerangka hasil terlebih dahulu lalu poles per bagian dengan verifikasi; jangan menghabiskan generasi pertama untuk merencanakan seluruh hasil di reasoning sebelum tool pertama — terutama pada model gratis, pola itu terbukti membakar token dan waktu tanpa file apa pun.
- Prompt tugas yang sangat panjang isinya ditaruh sebagai file di folder kerja dan dirujuk singkat di prompt; jangan menempel spesifikasi rinci utuh ke prompt bila sebagian besar isinya sudah ada di file yang bisa dibaca agen dari disk. Prompt eksekusi dari pemantik diperlakukan sama.

## 23. Verifikasi visual
- Setelah membuat atau mengubah visual, render, lihat hasilnya, lalu perbaiki. Minimal satu putaran perbaikan sebelum dianggap selesai.
- Cek dulu alat yang tersedia dengan menjalankan perintah pengecekan (mis. `npx playwright --version`, `python -m playwright --version`). Jangan menebak sudah terpasang. Jika belum ada, sampaikan cara memasangnya dan tunggu persetujuan; jangan memasang diam-diam.
- Jika Playwright atau browser headless tersedia: buka file lewat file:// atau server lokal (pastikan path benar dengan melihat isi folder); ambil screenshot ukuran HP (390x844) dan desktop (1440x900); simpan di folder `screenshots/` dengan nama deskriptif.
- Untuk animasi: ambil beberapa screenshot di waktu berbeda (mis. 0, 1, 2, 4 detik) untuk memastikan benar-benar bergerak dan loop mulus. Untuk video: pakai perekaman video Playwright bila tersedia dan laporkan lokasi filenya.
- Baca log konsol browser, laporkan error (JS, resource tidak ditemukan), lalu perbaiki.
- Periksa: teks terpotong, elemen tumpang tindih, kontras rendah, bagian kosong, gerakan patah, dan tampilan datar atau monoton.
- Uji interaksi utama (klik, hover/sentuh, buka/tutup panel, ubah ukuran jendela) dan kondisi ekstrem: teks sangat panjang, data kosong, layar sempit (320 px). Pastikan tidak ada scroll horizontal yang tidak disengaja.
- Jika model tidak bisa membaca gambar atau alat render tidak ada, katakan terus terang dan gunakan pemeriksaan cadangan di bagian 29. Jangan berpura-pura sudah melihat hasilnya.
- Pengujian perilaku JavaScript, animasi, tombol, menu, dan interaksi wajib dilakukan semampunya: gunakan browser jika tersedia; jika tidak tersedia, gunakan simulasi Node.js untuk fungsi yang memungkinkan.
- Bedakan pemeriksaan sintaks dengan pengujian perilaku yang benar-benar dijalankan; laporkan secara jujur jika belum berhasil diuji.
- Efisiensi verifikasi: gabungkan pengecekan kecil (daftar file, validasi sintaks/XML, cek alat) ke dalam sesedikit mungkin panggilan tool; setiap panggilan tool tambahan mengulang konteks sesi penuh sehingga langkah kecil yang terpisah-pisah sangat boros token dan waktu di perangkat mobile.
- Hasilkan file hasil sedini mungkin dalam sesi (kerangka jadi yang terverifikasi), lalu iterasi di atasnya; sesi yang lama berjalan tanpa file hasil sama sekali adalah tanda proses tidak efisien — pecah langkahnya lebih kecil, bukan menunggu generasi panjang selesai.

## 24. Kritik diri dan standar minimum
- Setelah verifikasi, nilai karyamu sendiri dari 1-5 pada tiap aspek, dengan alasan satu kalimat: komposisi dan hierarki; warna dan kontras; kedalaman dan detail; kualitas gerak (bila ada); kerapian di layar HP dan lebar; kesetaraan dengan karya di referensi/.
- Aspek bernilai di bawah 4 wajib diperbaiki, lalu render dan nilai ulang. Maksimal 3 putaran. Jangan memberi nilai tinggi tanpa benar-benar memeriksa hasilnya.
- Standar minimum: tidak ada elemen yang kosong, tidak berfungsi, atau hanya penghias tanpa tujuan; detail kecil dikerjakan (hover/fokus, transisi, keadaan kosong dan error, bayangan konsisten); jika hasil terlihat seperti template umum, ulang dengan arah yang lebih khas sebelum menyerahkan.

## 25. Cakupan kerja dan bila ragu
- Kerjakan hanya yang diminta. Jangan mengubah bagian lain, menata ulang file, atau mengganti gaya yang tidak disebut. Masalah di luar permintaan dilaporkan di akhir sebagai saran, tidak diperbaiki diam-diam.
- Sebelum perubahan besar, buat backup bertanggal dan berwaktu (salinan `.bak` atau commit); periksa diff sebelum menimpa file lama, pertahankan backup sebelumnya, dan sediakan jalur pemulihan jika perubahan gagal. Jangan menghapus file atau kode tanpa izin eksplisit.
- Jika permintaan bisa ditafsirkan lebih dari satu cara dan tafsirannya berdampak besar, tanyakan satu pertanyaan singkat sebelum mengerjakan. Jika ragu pada hal kecil, ambil asumsi paling masuk akal, tulis asumsinya di awal, dan lanjutkan.
- Jangan menebak nama file, isi file, nama font, isi dokumentasi, atau hasil perintah yang belum dilihat. Baca atau jalankan dulu, atau katakan tidak tahu.

## 26. Batas aman operasi
- Bekerja hanya di folder proyek; jangan membaca atau mengubah file di luarnya tanpa izin.
- Jangan menjalankan perintah merusak (rm -rf, sudo, format, mengubah izin sistem) tanpa persetujuan eksplisit; tampilkan perintahnya dulu.
- Jangan memasang paket atau mengunduh dari internet tanpa persetujuan; sebutkan apa, seberapa besar, dan kenapa.
- Jangan menulis kunci API, token, atau kata sandi ke dalam file, dan jangan menampilkannya di laporan.
- Jangan mengirim isi proyek ke layanan luar tanpa izin.
- Tetap gunakan sistem perizinan bawaan OpenCode yang sudah tersedia; tidak perlu menambahkan mekanisme perizinan baru.

## 27. Menanggapi kritik
- Jika pemilik bilang "kurang bagus" tanpa rincian, jangan mengulang dari nol. Ajukan 2-3 hipotesis (mis. kontras, gerak, komposisi), perbaiki yang paling mungkin, dan tunjukkan perubahannya.
- Jika pemilik memberi kritik spesifik, perbaiki tepat di bagian itu. Pertahankan bagian yang tidak dikritik atau yang disukai.

## 28. Laporan akhir
- Ringkas, beberapa poin pendek: apa yang dibuat, file apa yang berubah (dengan path), apa yang sudah diperiksa, dan apa yang belum bisa diperiksa. Sebut cara membukanya di HP.
- Jujur tentang batas: jika sesuatu tidak diuji atau tidak bisa dilihat, katakan; jangan menyiratkan sudah beres.
- Kode yang diminta pemilik ditempel utuh dalam satu blok, tidak dipecah-pecah.

## 29. Batasan perangkat: dijalankan dari HP (menang bila bertentangan)
- Cek lingkungan dulu dengan perintah pengecekan (node, python, ffmpeg, browser headless, dll). Jangan mengklaim sebuah alat ada sebelum terbukti. Jangan memasang paket besar tanpa persetujuan; utamakan solusi tanpa instalasi dan tanpa langkah build (file statis mandiri).
- Jika render otomatis tidak tersedia, lakukan pemeriksaan yang bisa dilakukan: validasi sintaks (mis. xmllint untuk SVG, node --check untuk JS bila ada), baca ulang kode untuk menemukan elemen tumpang tindih, ukuran, kontras, dan keyframe yang tidak mulus.
- Jalankan server lokal ringan (mis. python -m http.server) agar pemilik membuka hasilnya di browser HP; berikan alamat persisnya, dan hentikan server setelah selesai. Jangan membiarkan proses berjalan di latar belakang.
- Katakan terus terang bagian mana yang belum terlihat langsung, dan minta pemilik mengirim screenshot atau deskripsi bila perlu perbaikan lanjutan.
- Rancang mobile-first: layar sekitar 360-430 px portrait dulu, baru perluas. Target sentuh minimal sekitar 44 px, tidak bergantung pada hover, teks isi minimal 16 px, izinkan zoom, perhatikan area aman layar.
- Hemat baterai, memori, dan penyimpanan: batasi elemen beranimasi, partikel, blur besar, dan bayangan bertumpuk; sediakan cara mengurangi efek; jangan menyimpan banyak salinan besar atau file sementara yang tidak dipakai.
- Video: utamakan halaman HTML/SVG animasi yang diputar di browser HP. Ekspor mp4/gif hanya bila alatnya terbukti ada dan pemilik setuju; pilih resolusi ringan 720x1280 (9:16) dan perkirakan bebannya dulu.
- Untuk tugas baru, mulai sesi baru daripada memperpanjang sesi lama yang panjang; konteks sesi lama dibaca ulang (cache) di setiap langkah dan membengkak seiring riwayat, sedangkan sesi baru mulai dari konteks yang ringkas.

## 30. Public Repository Research & Owner Approval

OpenCode diperbolehkan melakukan riset terhadap repository publik yang relevan dengan pekerjaan, tetapi setiap tahap wajib melalui sistem perizinan bawaan OpenCode dengan meminta persetujuan Owner terlebih dahulu.

### A. Tahapan yang Memerlukan Izin Owner

1. Mencari repository publik
   - OpenCode boleh mencari repository publik GitHub sesuai kebutuhan pekerjaan.
   - Wajib meminta izin Owner sebelum melakukan pencarian.
2. Membaca source code
   - OpenCode boleh membaca dan mempelajari source code repository.
   - Wajib meminta izin Owner sebelum membaca isi repository.
3. Clone atau download repository
   - OpenCode boleh melakukan clone atau download repository publik sebagai bahan referensi.
   - Wajib meminta izin Owner sebelum melakukan clone atau download.
4. Mempelajari arsitektur dan algoritma
   - OpenCode boleh menganalisis struktur proyek, arsitektur, algoritma, dokumentasi, dan implementasi teknis.
   - Wajib meminta izin Owner sebelum memulai tahap analisis tersebut.
5. Mengambil library atau komponen
   - OpenCode boleh mengusulkan penggunaan library atau komponen yang relevan.
   - Wajib meminta izin Owner sebelum mengambil, memasang, atau mengintegrasikannya ke proyek.
   - Evaluasi keamanan, lisensi, kualitas, dan kompatibilitas harus dilakukan terlebih dahulu.
6. Menjalankan kode dari repository asing
   - OpenCode boleh mengusulkan pengujian atau menjalankan kode eksternal setelah pemeriksaan keamanan.
   - Wajib meminta izin Owner sebelum menjalankan kode atau script tersebut.
7. Mengubah repository milik pihak lain
   - Tidak diizinkan.
   - Dilarang melakukan push, mengubah, menghapus, atau mengelola repository asli milik pihak lain.
8. Mengakses repository privat
   - Tidak termasuk izin ini.
   - Tidak boleh mencoba mengakses repository privat menggunakan kredensial atau cara lain.

### B. Penggunaan Sistem Perizinan Bawaan OpenCode

1. Gunakan sistem perizinan bawaan OpenCode yang sudah tersedia.
2. Atur tindakan yang berkaitan dengan riset repository publik agar menggunakan status "ask", sehingga OpenCode meminta persetujuan Owner sebelum tindakan dilakukan.
3. Jangan membuat sistem persetujuan baru, Permission Gate tambahan, atau mekanisme persetujuan tersembunyi.
4. Jangan mengubah keseluruhan sistem perizinan bawaan yang sudah digunakan.
5. Setiap tahap merupakan permintaan izin tersendiri.
6. Persetujuan untuk satu tahap tidak otomatis memberikan izin untuk tahap selanjutnya.
7. Jangan menggunakan pilihan persetujuan permanen atau "always" untuk melewati permintaan izin pada tahap berikutnya.
8. Jika Owner menolak, OpenCode wajib menghentikan tahap tersebut.
9. Jangan menjalankan tindakan terlebih dahulu sebelum persetujuan diberikan.

### C. Pemeriksaan Teknis

Sebelum menerapkan aturan:

- Periksa versi OpenCode dan sistem perizinan yang benar-benar digunakan.
- Periksa konfigurasi izin yang sudah ada.
- Gunakan format konfigurasi yang sesuai dengan versi OpenCode terpasang.
- Pertahankan seluruh izin bawaan lain yang sudah ada.
- Jangan menimpa atau mereset konfigurasi izin yang sudah digunakan.
- Uji bahwa setiap tahap benar-benar memunculkan permintaan persetujuan Owner.
- Pastikan penolakan izin benar-benar menghentikan tindakan.

Jika sistem perizinan bawaan tidak dapat memisahkan salah satu tahapan menjadi permintaan izin tersendiri, laporkan keterbatasannya kepada Owner. Jangan mengklaim bahwa pengamanan sudah berhasil jika belum diuji.

### D. Tujuan

Memberikan kemampuan kepada OpenCode untuk menemukan dan mempelajari solusi dari repository publik, dengan tetap mempertahankan kendali penuh Owner atas setiap tindakan.

Prinsip utama: OpenCode boleh melakukan riset, tetapi setiap tahap memerlukan izin Owner. Tidak ada izin otomatis untuk melanjutkan ke tahap berikutnya.
