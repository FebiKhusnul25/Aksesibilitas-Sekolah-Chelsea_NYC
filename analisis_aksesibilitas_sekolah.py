# =============================================================================
# ANALISIS AKSESIBILITAS SEKOLAH TERHADAP STASIUN SUBWAY DI CHELSEA, NYC
# =============================================================================
# Script ini melakukan analisis spasial multi-radius untuk menentukan
# sekolah mana saja yang terjangkau oleh stasiun subway dalam radius tertentu.
# Output: Peta interaktif Folium + Grafik Statistik + Laporan di Terminal
# =============================================================================

import sys
import io

# Atur encoding stdout ke UTF-8 agar karakter Unicode tampil benar di terminal Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import geopandas as gpd
import folium
from folium import plugins
import matplotlib
matplotlib.use('Agg')  # Gunakan backend non-interaktif agar tidak memerlukan GUI
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import pandas as pd
import numpy as np
import os
import warnings
import webbrowser
from shapely.geometry import Point

# Abaikan warning yang tidak penting agar output terminal lebih bersih
warnings.filterwarnings('ignore')

# =====================================================================
# KONFIGURASI PATH DATA
# =====================================================================
# Tentukan path ke masing-masing shapefile secara otomatis
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PATH_BATAS_WILAYAH = os.path.join(BASE_DIR, "nynta2020_26b", "nynta2020_26b", "nynta2020.shp")
PATH_SUBWAY = os.path.join(BASE_DIR, "MTA Subway Stations_20260528",
                           "geo_export_2066bd9c-434f-4dcd-bd4a-7deadd3a9022.shp")
PATH_SEKOLAH = os.path.join(BASE_DIR, "SchoolPoints_APS_2024_08_28",
                            "SchoolPoints_APS_2024_08_28.shp")

# Konfigurasi multi-radius analisis (dalam meter)
DAFTAR_RADIUS = [250, 500, 750]

# CRS target: EPSG:32618 (UTM Zone 18N - New York) untuk perhitungan jarak akurat
CRS_METRIK = "EPSG:32618"
CRS_WGS84 = "EPSG:4326"

# Konfigurasi warna buffer untuk setiap radius (dari kecil ke besar)
WARNA_BUFFER = {
    250: {'fill': '#e74c3c', 'border': '#c0392b', 'nama': 'Buffer 250m'},  # Merah
    500: {'fill': '#f39c12', 'border': '#e67e22', 'nama': 'Buffer 500m'},  # Oranye
    750: {'fill': '#2ecc71', 'border': '#27ae60', 'nama': 'Buffer 750m'},  # Hijau
}

print("=" * 70)
print("  ANALISIS AKSESIBILITAS SEKOLAH - STASIUN SUBWAY CHELSEA, NYC")
print("=" * 70)
print()

# =====================================================================
# LANGKAH 1: MEMBACA DATA MENTAH SHAPEFILE
# =====================================================================
print("[1/7] Membaca data shapefile...")

# Baca data batas wilayah NTA (Neighborhood Tabulation Area)
gdf_nta = gpd.read_file(PATH_BATAS_WILAYAH)
print(f"  ✓ Batas Wilayah NTA   : {len(gdf_nta)} fitur, CRS = {gdf_nta.crs}")

# Baca data stasiun subway MTA
gdf_subway = gpd.read_file(PATH_SUBWAY)
print(f"  ✓ Stasiun Subway      : {len(gdf_subway)} fitur, CRS = {gdf_subway.crs}")

# Baca data titik sekolah
gdf_sekolah = gpd.read_file(PATH_SEKOLAH)
print(f"  ✓ Titik Sekolah       : {len(gdf_sekolah)} fitur, CRS = {gdf_sekolah.crs}")
print()

# =====================================================================
# LANGKAH 2: FILTER WILAYAH CHELSEA
# =====================================================================
print("[2/7] Memfilter wilayah Chelsea...")

# Kolom NTAName berisi nama wilayah, filter untuk "Chelsea-Hudson Yards"
gdf_chelsea = gdf_nta[gdf_nta['NTAName'].str.contains('Chelsea', case=False, na=False)].copy()
print(f"  ✓ Wilayah Chelsea ditemukan: {len(gdf_chelsea)} fitur")
print(f"    Nama wilayah: {gdf_chelsea['NTAName'].tolist()}")
print()

# =====================================================================
# LANGKAH 3: REPROJECT SEMUA DATA KE CRS METRIK (EPSG:32618)
# =====================================================================
print("[3/7] Melakukan reproject CRS ke EPSG:32618 (UTM Zone 18N)...")

# Reproject semua data ke CRS metrik untuk perhitungan jarak yang akurat
# Data NTA asli dalam EPSG:2263 (NY State Plane)
# Data Subway asli dalam EPSG:4326 (WGS84)
# Data Sekolah asli dalam EPSG:3857 (Web Mercator)
gdf_chelsea_utm = gdf_chelsea.to_crs(CRS_METRIK)
gdf_subway_utm = gdf_subway.to_crs(CRS_METRIK)
gdf_sekolah_utm = gdf_sekolah.to_crs(CRS_METRIK)

print(f"  ✓ Chelsea    : {gdf_chelsea.crs} → {gdf_chelsea_utm.crs}")
print(f"  ✓ Subway     : {gdf_subway.crs} → {gdf_subway_utm.crs}")
print(f"  ✓ Sekolah    : {gdf_sekolah.crs} → {gdf_sekolah_utm.crs}")
print()

# =====================================================================
# LANGKAH 4: CLIP DATA SUBWAY DAN SEKOLAH KE WILAYAH CHELSEA
# =====================================================================
print("[4/7] Melakukan clip data ke batas wilayah Chelsea...")

# Clip stasiun subway yang berada di dalam wilayah Chelsea
gdf_subway_chelsea = gpd.clip(gdf_subway_utm, gdf_chelsea_utm)
print(f"  ✓ Stasiun Subway di Chelsea : {len(gdf_subway_chelsea)} stasiun")

# Clip sekolah yang berada di dalam wilayah Chelsea
gdf_sekolah_chelsea = gpd.clip(gdf_sekolah_utm, gdf_chelsea_utm)
print(f"  ✓ Sekolah di Chelsea        : {len(gdf_sekolah_chelsea)} sekolah")

# Penanganan jika tidak ada data subway ditemukan: perluas batas 200m
if len(gdf_subway_chelsea) == 0:
    print("\n  ⚠ Tidak ada stasiun subway di dalam Chelsea!")
    print("    Memperluas pencarian dengan buffer 200m dari batas Chelsea...")
    gdf_chelsea_expanded = gdf_chelsea_utm.copy()
    gdf_chelsea_expanded['geometry'] = gdf_chelsea_expanded.geometry.buffer(200)
    gdf_subway_chelsea = gpd.clip(gdf_subway_utm, gdf_chelsea_expanded)
    print(f"    ✓ Stasiun Subway ditemukan: {len(gdf_subway_chelsea)} stasiun")

# Penanganan jika tidak ada sekolah ditemukan: perluas batas 200m
if len(gdf_sekolah_chelsea) == 0:
    print("\n  ⚠ Tidak ada sekolah di dalam Chelsea!")
    print("    Memperluas pencarian dengan buffer 200m dari batas Chelsea...")
    if 'gdf_chelsea_expanded' not in dir():
        gdf_chelsea_expanded = gdf_chelsea_utm.copy()
        gdf_chelsea_expanded['geometry'] = gdf_chelsea_expanded.geometry.buffer(200)
    gdf_sekolah_chelsea = gpd.clip(gdf_sekolah_utm, gdf_chelsea_expanded)
    print(f"    ✓ Sekolah ditemukan: {len(gdf_sekolah_chelsea)} sekolah")

# Tampilkan nama stasiun subway yang ditemukan
if len(gdf_subway_chelsea) > 0:
    print(f"\n  📍 Daftar Stasiun Subway di Chelsea:")
    for i, row in gdf_subway_chelsea.iterrows():
        print(f"     • {row['stop_name']} (Line: {row['line']})")

# Tampilkan nama sekolah yang ditemukan
if len(gdf_sekolah_chelsea) > 0:
    print(f"\n  🏫 Daftar Sekolah di Chelsea:")
    for i, row in gdf_sekolah_chelsea.iterrows():
        print(f"     • {row['Name']}")

print()

# =====================================================================
# LANGKAH 5: MULTI-RADIUS BUFFER + DISSOLVE + SPATIAL JOIN
# =====================================================================
print("[5/7] Melakukan analisis multi-radius Buffer + Dissolve + Spatial Join...")
print()

# Dictionary untuk menyimpan hasil analisis setiap radius
hasil_analisis = {}
buffer_layers = {}

for radius in DAFTAR_RADIUS:
    print(f"  ── Analisis Radius {radius}m ──")

    # STEP 5a: BUFFER - Buat area buffer di sekitar setiap stasiun subway
    gdf_buffer = gdf_subway_chelsea.copy()
    gdf_buffer['geometry'] = gdf_buffer.geometry.buffer(radius)
    print(f"    ✓ Buffer {radius}m dibuat untuk {len(gdf_buffer)} stasiun")

    # STEP 5b: DISSOLVE - Gabungkan semua buffer menjadi satu area poligon tunggal
    gdf_buffer_dissolved = gdf_buffer.dissolve()
    gdf_buffer_dissolved = gdf_buffer_dissolved.reset_index(drop=True)
    print(f"    ✓ Buffer dissolved menjadi {len(gdf_buffer_dissolved)} area gabungan")

    # Hitung luas area buffer dalam meter persegi dan hektar
    luas_m2 = gdf_buffer_dissolved.geometry.area.sum()
    luas_ha = luas_m2 / 10000
    print(f"    ✓ Luas area buffer: {luas_m2:,.0f} m² ({luas_ha:.2f} ha)")

    # STEP 5c: SPATIAL JOIN (Intersect) - Tentukan sekolah di dalam buffer
    sekolah_joined = gpd.sjoin(
        gdf_sekolah_chelsea,
        gdf_buffer_dissolved[['geometry']],
        how='left',
        predicate='intersects'
    )

    # Tandai sekolah yang terjangkau (punya index_right = ada intersect dengan buffer)
    kolom_flag = f'terjangkau_{radius}m'
    sekolah_joined[kolom_flag] = sekolah_joined['index_right'].notna()

    # Hapus kolom index_right agar tidak mengganggu proses selanjutnya
    sekolah_joined = sekolah_joined.drop(columns=['index_right'])

    # Hitung statistik aksesibilitas
    total_sekolah = len(gdf_sekolah_chelsea)
    jumlah_terjangkau = int(sekolah_joined[kolom_flag].sum())
    jumlah_tidak_terjangkau = total_sekolah - jumlah_terjangkau
    persen_terjangkau = (jumlah_terjangkau / total_sekolah * 100) if total_sekolah > 0 else 0
    persen_tidak_terjangkau = 100 - persen_terjangkau

    print(f"    ✓ Sekolah terjangkau      : {jumlah_terjangkau} ({persen_terjangkau:.1f}%)")
    print(f"    ✓ Sekolah tidak terjangkau : {jumlah_tidak_terjangkau} ({persen_tidak_terjangkau:.1f}%)")
    print()

    # Simpan hasil analisis ke dictionary
    hasil_analisis[radius] = {
        'total': total_sekolah,
        'terjangkau': jumlah_terjangkau,
        'tidak_terjangkau': jumlah_tidak_terjangkau,
        'persen_terjangkau': persen_terjangkau,
        'persen_tidak_terjangkau': persen_tidak_terjangkau,
        'data_sekolah': sekolah_joined,
        'kolom_flag': kolom_flag,
        'luas_m2': luas_m2,
        'luas_ha': luas_ha
    }

    # Simpan buffer dissolved (konversi ke WGS84 untuk peta Folium)
    buffer_layers[radius] = gdf_buffer_dissolved.to_crs(CRS_WGS84)

# =====================================================================
# LANGKAH 6: CETAK STATISTIK LENGKAP DI TERMINAL
# =====================================================================
print("[6/7] Menampilkan ringkasan statistik lengkap...")
print()
print("╔" + "═" * 68 + "╗")
print("║" + " RINGKASAN STATISTIK AKSESIBILITAS SEKOLAH - CHELSEA, NYC ".center(68) + "║")
print("╠" + "═" * 68 + "╣")
print("║" + f"  Total Stasiun Subway di Chelsea : {len(gdf_subway_chelsea)} stasiun".ljust(68) + "║")
print("║" + f"  Total Sekolah di Chelsea        : {hasil_analisis[DAFTAR_RADIUS[0]]['total']} sekolah".ljust(68) + "║")
print("╠" + "═" * 68 + "╣")

# Header tabel perbandingan multi-radius
header = "  {:^10s} │ {:^10s} │ {:^10s} │ {:^9s} │ {:^9s}".format(
    "Radius", "Terjangkau", "Tidak", "% Akses", "% Tidak"
)
print("║" + header.ljust(68) + "║")
separator = "  " + "─" * 10 + "─┼─" + "─" * 10 + "─┼─" + "─" * 10 + "─┼─" + "─" * 9 + "─┼─" + "─" * 9
print("║" + separator.ljust(68) + "║")

for radius in DAFTAR_RADIUS:
    data = hasil_analisis[radius]
    row = "  {:^10s} │ {:^10d} │ {:^10d} │ {:^8.1f}% │ {:^8.1f}%".format(
        f"{radius}m",
        data['terjangkau'],
        data['tidak_terjangkau'],
        data['persen_terjangkau'],
        data['persen_tidak_terjangkau']
    )
    print("║" + row.ljust(68) + "║")

print("╚" + "═" * 68 + "╝")
print()

# Insight tambahan: peningkatan antar radius
print("  📊 INSIGHT PENINGKATAN AKSESIBILITAS:")
for i in range(len(DAFTAR_RADIUS) - 1):
    r1 = DAFTAR_RADIUS[i]
    r2 = DAFTAR_RADIUS[i + 1]
    selisih = hasil_analisis[r2]['terjangkau'] - hasil_analisis[r1]['terjangkau']
    selisih_persen = hasil_analisis[r2]['persen_terjangkau'] - hasil_analisis[r1]['persen_terjangkau']
    print(f"  • Peningkatan dari {r1}m → {r2}m: +{selisih} sekolah (+{selisih_persen:.1f}%)")

# Insight luas area
print()
print("  📐 LUAS AREA BUFFER:")
for radius in DAFTAR_RADIUS:
    data = hasil_analisis[radius]
    print(f"  • Buffer {radius}m: {data['luas_m2']:,.0f} m² ({data['luas_ha']:.2f} ha)")
print()

# =====================================================================
# LANGKAH 7: MEMBUAT PETA INTERAKTIF DENGAN FOLIUM
# =====================================================================
print("[7/7] Membuat peta interaktif Folium...")

# Konversi semua data ke WGS84 (EPSG:4326) karena Folium memerlukan koordinat lat/lon
gdf_chelsea_wgs = gdf_chelsea_utm.to_crs(CRS_WGS84)
gdf_subway_wgs = gdf_subway_chelsea.to_crs(CRS_WGS84)
gdf_sekolah_wgs = gdf_sekolah_chelsea.to_crs(CRS_WGS84)

# Hitung titik tengah Chelsea untuk posisi awal peta
centroid = gdf_chelsea_wgs.geometry.union_all().centroid
center_lat = centroid.y
center_lon = centroid.x

# Buat peta dasar Folium tanpa tile default (akan ditambahkan secara manual)
peta = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=15,
    tiles=None,
    control_scale=True,
    prefer_canvas=True
)

# --- BASEMAP TILES: Beberapa opsi tampilan peta ---
folium.TileLayer(
    tiles='CartoDB positron',
    name='🗺️ CartoDB Light',
    control=True
).add_to(peta)

folium.TileLayer(
    tiles='CartoDB dark_matter',
    name='🌙 CartoDB Dark',
    control=True
).add_to(peta)

folium.TileLayer(
    tiles='OpenStreetMap',
    name='🌍 OpenStreetMap',
    control=True
).add_to(peta)

# --- LAYER 1: BATAS WILAYAH CHELSEA (Poligon dengan garis putus-putus) ---
layer_chelsea = folium.FeatureGroup(name='🏙️ Batas Wilayah Chelsea', show=True)
folium.GeoJson(
    gdf_chelsea_wgs.to_json(),
    style_function=lambda x: {
        'fillColor': '#3498db',
        'color': '#2980b9',
        'weight': 3,
        'fillOpacity': 0.06,
        'dashArray': '10, 5'
    },
    tooltip=folium.GeoJsonTooltip(
        fields=['NTAName'],
        aliases=['Wilayah:'],
        style='font-size:13px; font-weight:bold;'
    )
).add_to(layer_chelsea)
layer_chelsea.add_to(peta)

# --- LAYER 2: BUFFER MULTI-RADIUS (Poligon transparan, dari terbesar ke terkecil) ---
# Urut dari terbesar agar buffer kecil tetap terlihat di atasnya
for radius in sorted(DAFTAR_RADIUS, reverse=True):
    warna = WARNA_BUFFER[radius]
    # Hanya tampilkan buffer 500m secara default, sisanya bisa diaktifkan manual
    tampil_default = (radius == 500)
    layer_buffer = folium.FeatureGroup(
        name=f'📐 {warna["nama"]}',
        show=tampil_default
    )

    folium.GeoJson(
        buffer_layers[radius].to_json(),
        style_function=lambda x, w=warna: {
            'fillColor': w['fill'],
            'color': w['border'],
            'weight': 2,
            'fillOpacity': 0.18,
        },
        tooltip=f"Area jangkauan {radius}m dari stasiun subway"
    ).add_to(layer_buffer)
    layer_buffer.add_to(peta)

# --- LAYER 3: STASIUN SUBWAY (Marker biru dengan ikon kereta) ---
layer_subway = folium.FeatureGroup(name='🚇 Stasiun Subway', show=True)

for idx, row in gdf_subway_wgs.iterrows():
    lat = row.geometry.y
    lon = row.geometry.x
    nama_stasiun = row['stop_name']
    line_info = row['line']
    daytime = row.get('daytime_ro', 'N/A')

    # Popup informatif dengan styling HTML yang rapi
    popup_html = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; min-width: 240px; padding: 8px;">
        <h4 style="margin:0 0 8px 0; color:#2c3e50; border-bottom: 2px solid #3498db; padding-bottom:6px;">
            🚇 {nama_stasiun}
        </h4>
        <table style="font-size:12px; width:100%; border-collapse: collapse;">
            <tr><td style="color:#7f8c8d; padding:3px 0;">Line</td>
                <td style="font-weight:bold; padding:3px 0;">{line_info}</td></tr>
            <tr><td style="color:#7f8c8d; padding:3px 0;">Route</td>
                <td style="font-weight:bold; padding:3px 0;">{daytime}</td></tr>
            <tr><td style="color:#7f8c8d; padding:3px 0;">Koordinat</td>
                <td style="padding:3px 0;">{lat:.5f}, {lon:.5f}</td></tr>
        </table>
    </div>
    """

    folium.Marker(
        location=[lat, lon],
        popup=folium.Popup(popup_html, max_width=320),
        tooltip=f"🚇 {nama_stasiun}",
        icon=folium.Icon(
            color='blue',
            icon='train',
            prefix='fa'
        )
    ).add_to(layer_subway)

layer_subway.add_to(peta)

# --- LAYER 4: SEKOLAH (Hijau = terjangkau, Merah = tidak terjangkau, ref: 500m) ---
# Gunakan radius 500m sebagai referensi default untuk klasifikasi visual
radius_referensi = 500
data_ref = hasil_analisis[radius_referensi]
sekolah_ref = data_ref['data_sekolah']
kolom_flag = data_ref['kolom_flag']

# Konversi data sekolah hasil spatial join ke WGS84 untuk plotting
sekolah_ref_wgs = sekolah_ref.to_crs(CRS_WGS84)

# Buat 2 sub-layer: sekolah terjangkau dan tidak terjangkau
layer_sekolah_terjangkau = folium.FeatureGroup(
    name=f'🟢 Sekolah Terjangkau ({radius_referensi}m)',
    show=True
)
layer_sekolah_tidak = folium.FeatureGroup(
    name=f'🔴 Sekolah Tidak Terjangkau ({radius_referensi}m)',
    show=True
)

for idx, row in sekolah_ref_wgs.iterrows():
    lat = row.geometry.y
    lon = row.geometry.x
    nama_sekolah = row['Name']
    terjangkau = row[kolom_flag]

    # Hitung jarak ke stasiun subway terdekat (konversi ke UTM untuk akurasi)
    sekolah_point_utm = gpd.GeoSeries(
        [row.geometry], crs=CRS_WGS84
    ).to_crs(CRS_METRIK).iloc[0]
    jarak_min = gdf_subway_chelsea.geometry.distance(sekolah_point_utm).min()

    # Tentukan stasiun terdekat
    idx_terdekat = gdf_subway_chelsea.geometry.distance(sekolah_point_utm).idxmin()
    nama_stasiun_terdekat = gdf_subway_chelsea.loc[idx_terdekat, 'stop_name']

    # Tentukan warna marker dan status berdasarkan klasifikasi
    if terjangkau:
        status = "✅ TERJANGKAU"
        warna_marker = "green"
        layer_target = layer_sekolah_terjangkau
    else:
        status = "❌ TIDAK TERJANGKAU"
        warna_marker = "red"
        layer_target = layer_sekolah_tidak

    # Popup informatif HTML untuk setiap sekolah
    popup_html = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; min-width: 260px; padding: 8px;">
        <h4 style="margin:0 0 8px 0; color:#2c3e50;
            border-bottom: 2px solid {'#27ae60' if terjangkau else '#e74c3c'};
            padding-bottom:6px;">
            🎓 {nama_sekolah}
        </h4>
        <table style="font-size:12px; width:100%; border-collapse: collapse;">
            <tr>
                <td style="color:#7f8c8d; padding:3px 0;">Status ({radius_referensi}m)</td>
                <td style="font-weight:bold; padding:3px 0;
                    color:{'#27ae60' if terjangkau else '#e74c3c'};">{status}</td>
            </tr>
            <tr>
                <td style="color:#7f8c8d; padding:3px 0;">Subway Terdekat</td>
                <td style="font-weight:bold; padding:3px 0;">🚇 {nama_stasiun_terdekat}</td>
            </tr>
            <tr>
                <td style="color:#7f8c8d; padding:3px 0;">Jarak Terdekat</td>
                <td style="font-weight:bold; padding:3px 0;">{jarak_min:.0f} meter</td>
            </tr>
            <tr>
                <td style="color:#7f8c8d; padding:3px 0;">Koordinat</td>
                <td style="padding:3px 0;">{lat:.5f}, {lon:.5f}</td>
            </tr>
        </table>
    </div>
    """

    folium.Marker(
        location=[lat, lon],
        popup=folium.Popup(popup_html, max_width=340),
        tooltip=f"🎓 {nama_sekolah} | {status} | {jarak_min:.0f}m",
        icon=folium.Icon(
            color=warna_marker,
            icon='graduation-cap',
            prefix='fa'
        )
    ).add_to(layer_target)

layer_sekolah_terjangkau.add_to(peta)
layer_sekolah_tidak.add_to(peta)

# --- LAYER CONTROL: Toggle untuk semua layer ---
folium.LayerControl(collapsed=False).add_to(peta)

# --- PLUGIN: Fullscreen button ---
plugins.Fullscreen(
    position='topleft',
    title='Fullscreen',
    title_cancel='Keluar Fullscreen'
).add_to(peta)

# --- PLUGIN: Minimap di pojok kanan bawah ---
plugins.MiniMap(
    toggle_display=True,
    tile_layer='CartoDB positron'
).add_to(peta)

# --- HTML: Judul peta di bagian atas ---
title_html = '''
<div style="position: fixed;
            top: 10px; left: 50%; transform: translateX(-50%);
            z-index: 9999;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 12px 24px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.3);
            font-family: 'Segoe UI', Arial, sans-serif;">
    <h3 style="margin:0; color:white; font-size:15px; text-align:center;">
        🗺️ Aksesibilitas Sekolah terhadap Stasiun Subway<br>
        <span style="font-size:12px; font-weight:normal; opacity:0.9;">
            Chelsea, New York City | Multi-Radius Analysis (250m / 500m / 750m)
        </span>
    </h3>
</div>
'''
peta.get_root().html.add_child(folium.Element(title_html))

# --- HTML: Legenda kustom di pojok kiri bawah ---
legend_html = '''
<div style="position: fixed;
            bottom: 30px; left: 10px;
            z-index: 9999;
            background: rgba(255,255,255,0.95);
            padding: 14px 18px;
            border-radius: 10px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.2);
            font-family: 'Segoe UI', Arial, sans-serif;
            font-size: 12px;
            line-height: 1.9;">
    <b style="font-size:13px; color:#2c3e50;">📋 Legenda</b><br>
    <span style="color:#2980b9;">━━</span> Batas Chelsea<br>
    <span style="color:#2980b9;">🔵</span> Stasiun Subway<br>
    <span style="color:#27ae60;">🟢</span> Sekolah Terjangkau (500m)<br>
    <span style="color:#e74c3c;">🔴</span> Sekolah Tidak Terjangkau<br>
    <span style="background:#e74c3c;color:white;padding:0 5px;border-radius:3px;">█</span> Buffer 250m<br>
    <span style="background:#f39c12;color:white;padding:0 5px;border-radius:3px;">█</span> Buffer 500m<br>
    <span style="background:#2ecc71;color:white;padding:0 5px;border-radius:3px;">█</span> Buffer 750m
</div>
'''
peta.get_root().html.add_child(folium.Element(legend_html))

# =====================================================================
# LANGKAH 8: MEMBUAT GRAFIK STATISTIK DENGAN MATPLOTLIB + SEABORN
# =====================================================================
print("  Membuat grafik statistik perbandingan...")

# Set style seaborn untuk grafik yang lebih estetik
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams['figure.facecolor'] = '#f8f9fa'

fig, axes = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('Analisis Aksesibilitas Sekolah terhadap Stasiun Subway\nChelsea, New York City',
             fontsize=16, fontweight='bold', color='#2c3e50', y=1.02)

# --- GRAFIK 1: Bar Chart Perbandingan Jumlah ---
radius_labels = [f'{r}m' for r in DAFTAR_RADIUS]
terjangkau_vals = [hasil_analisis[r]['terjangkau'] for r in DAFTAR_RADIUS]
tidak_vals = [hasil_analisis[r]['tidak_terjangkau'] for r in DAFTAR_RADIUS]

x = np.arange(len(radius_labels))
width = 0.35

bars1 = axes[0].bar(x - width/2, terjangkau_vals, width, label='Terjangkau',
                     color='#27ae60', edgecolor='white', linewidth=1.5, zorder=3)
bars2 = axes[0].bar(x + width/2, tidak_vals, width, label='Tidak Terjangkau',
                     color='#e74c3c', edgecolor='white', linewidth=1.5, zorder=3)

axes[0].set_xlabel('Radius Buffer', fontsize=11, fontweight='bold')
axes[0].set_ylabel('Jumlah Sekolah', fontsize=11, fontweight='bold')
axes[0].set_title('Perbandingan Jumlah Sekolah\nper Radius', fontsize=13, fontweight='bold', color='#34495e')
axes[0].set_xticks(x)
axes[0].set_xticklabels(radius_labels)
axes[0].legend(loc='upper left', fontsize=9)
axes[0].grid(axis='y', alpha=0.3, zorder=0)
axes[0].yaxis.set_major_locator(mticker.MaxNLocator(integer=True))

# Label angka di atas setiap bar
for bar in bars1:
    h = bar.get_height()
    if h > 0:
        axes[0].annotate(f'{int(h)}', xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 4), textcoords="offset points", ha='center',
                        fontsize=10, fontweight='bold')
for bar in bars2:
    h = bar.get_height()
    if h > 0:
        axes[0].annotate(f'{int(h)}', xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 4), textcoords="offset points", ha='center',
                        fontsize=10, fontweight='bold')

# --- GRAFIK 2: Stacked Horizontal Bar Chart (Persentase) ---
persen_terjangkau = [hasil_analisis[r]['persen_terjangkau'] for r in DAFTAR_RADIUS]
persen_tidak = [hasil_analisis[r]['persen_tidak_terjangkau'] for r in DAFTAR_RADIUS]

axes[1].barh(radius_labels, persen_terjangkau, color='#27ae60',
             label='Terjangkau', edgecolor='white', linewidth=1.5)
axes[1].barh(radius_labels, persen_tidak, left=persen_terjangkau,
             color='#e74c3c', label='Tidak Terjangkau', edgecolor='white', linewidth=1.5)

# Label persentase di dalam bar
for i, (pt, pnt) in enumerate(zip(persen_terjangkau, persen_tidak)):
    if pt > 5:
        axes[1].text(pt/2, i, f'{pt:.1f}%', ha='center', va='center',
                    fontsize=10, fontweight='bold', color='white')
    if pnt > 5:
        axes[1].text(pt + pnt/2, i, f'{pnt:.1f}%', ha='center', va='center',
                    fontsize=10, fontweight='bold', color='white')

axes[1].set_xlabel('Persentase (%)', fontsize=11, fontweight='bold')
axes[1].set_title('Proporsi Aksesibilitas\nper Radius', fontsize=13, fontweight='bold', color='#34495e')
axes[1].legend(loc='lower right', fontsize=9)
axes[1].set_xlim(0, 100)

# --- GRAFIK 3: Line Chart Tren Aksesibilitas ---
axes[2].plot(radius_labels, persen_terjangkau, 'o-', color='#27ae60', linewidth=2.5,
             markersize=10, markerfacecolor='white', markeredgewidth=2.5,
             markeredgecolor='#27ae60', label='% Terjangkau', zorder=5)
axes[2].plot(radius_labels, persen_tidak, 's--', color='#e74c3c', linewidth=2.5,
             markersize=10, markerfacecolor='white', markeredgewidth=2.5,
             markeredgecolor='#e74c3c', label='% Tidak Terjangkau', zorder=5)

# Label angka pada data point
for i, (pt, pnt) in enumerate(zip(persen_terjangkau, persen_tidak)):
    axes[2].annotate(f'{pt:.1f}%', xy=(i, pt), xytext=(0, 12),
                    textcoords='offset points', ha='center', fontsize=10,
                    fontweight='bold', color='#27ae60')
    axes[2].annotate(f'{pnt:.1f}%', xy=(i, pnt), xytext=(0, -18),
                    textcoords='offset points', ha='center', fontsize=10,
                    fontweight='bold', color='#e74c3c')

axes[2].set_xlabel('Radius Buffer', fontsize=11, fontweight='bold')
axes[2].set_ylabel('Persentase (%)', fontsize=11, fontweight='bold')
axes[2].set_title('Tren Aksesibilitas\nterhadap Radius', fontsize=13, fontweight='bold', color='#34495e')
axes[2].legend(loc='center right', fontsize=9)
axes[2].set_ylim(-5, 105)
axes[2].grid(axis='y', alpha=0.3)

plt.tight_layout()

# Simpan grafik ke file PNG
grafik_path = os.path.join(BASE_DIR, "statistik_aksesibilitas_chelsea.png")
plt.savefig(grafik_path, dpi=150, bbox_inches='tight', facecolor='#f8f9fa')
plt.close()
print(f"  ✓ Grafik statistik disimpan: {grafik_path}")

# =====================================================================
# SIMPAN PETA INTERAKTIF DAN BUKA DI BROWSER
# =====================================================================
peta_path = os.path.join(BASE_DIR, "peta_aksesibilitas_chelsea.html")
peta.save(peta_path)
print(f"  ✓ Peta interaktif disimpan : {peta_path}")
print()

# Cetak ringkasan akhir
print("=" * 70)
print("  ✅ ANALISIS SELESAI!")
print("=" * 70)
print(f"  📂 Peta Interaktif  : {peta_path}")
print(f"  📊 Grafik Statistik : {grafik_path}")
print("=" * 70)

# Buka peta secara otomatis di browser default
webbrowser.open('file://' + os.path.abspath(peta_path))
print("\n  🌐 Peta telah dibuka di browser default Anda.")
print()
