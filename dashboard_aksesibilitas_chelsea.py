# =============================================================================
# DASHBOARD AKSESIBILITAS SEKOLAH TERHADAP STASIUN SUBWAY - CHELSEA, NYC
# =============================================================================
# Script ini menghasilkan Dashboard HTML satu halaman penuh dengan layout:
#   - Panel Kiri (Sidebar ~32%): Judul, Legenda, Pie Chart, Statistik, Tabel
#   - Panel Kanan (Peta ~68%): Kanvas peta interaktif Folium
#
# Output: Satu file "Dashboard_Aksesibilitas_Chelsea.html"
# =============================================================================

import sys
import io

# Atur encoding stdout ke UTF-8 agar karakter Unicode tampil benar di terminal Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import geopandas as gpd
import folium
from folium import plugins
import numpy as np
import os
import warnings
import webbrowser
import base64

# Abaikan warning yang tidak relevan agar output terminal lebih bersih
warnings.filterwarnings('ignore')

# =====================================================================
# KONFIGURASI PATH DATA & PARAMETER ANALISIS
# =====================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Path ke masing-masing shapefile
PATH_BATAS_WILAYAH = os.path.join(BASE_DIR, "nynta2020_26b", "nynta2020_26b", "nynta2020.shp")
PATH_SUBWAY = os.path.join(BASE_DIR, "MTA Subway Stations_20260528",
                           "geo_export_2066bd9c-434f-4dcd-bd4a-7deadd3a9022.shp")
PATH_SEKOLAH = os.path.join(BASE_DIR, "SchoolPoints_APS_2024_08_28",
                            "SchoolPoints_APS_2024_08_28.shp")

# Skenario multi-radius analisis (dalam meter)
DAFTAR_RADIUS = [250, 500, 750]

# Radius referensi utama untuk klasifikasi visual pada peta
RADIUS_REFERENSI = 500

# Sistem referensi koordinat
CRS_METRIK = "EPSG:32618"   # UTM Zone 18N (New York) - untuk perhitungan jarak
CRS_WGS84  = "EPSG:4326"    # WGS84 - untuk Folium (lat/lon)

# Skema warna buffer (keluarga biru muda transparan)
WARNA_BUFFER = {
    250: {'fill': '#1565C0', 'border': '#0D47A1', 'opacity': 0.22, 'nama': 'Buffer 250m'},
    500: {'fill': '#42A5F5', 'border': '#1E88E5', 'opacity': 0.16, 'nama': 'Buffer 500m'},
    750: {'fill': '#90CAF9', 'border': '#64B5F6', 'opacity': 0.10, 'nama': 'Buffer 750m'},
}

# Seed untuk numpy agar jittering konsisten setiap kali dijalankan
np.random.seed(42)

print("=" * 70)
print("  DASHBOARD AKSESIBILITAS SEKOLAH - STASIUN SUBWAY CHELSEA, NYC")
print("=" * 70)
print()

# =====================================================================
# LANGKAH 1: MEMBACA DATA MENTAH SHAPEFILE
# =====================================================================
print("[1/8] Membaca data shapefile...")

gdf_nta     = gpd.read_file(PATH_BATAS_WILAYAH)
gdf_subway  = gpd.read_file(PATH_SUBWAY)
gdf_sekolah = gpd.read_file(PATH_SEKOLAH)

print(f"  ✓ Batas Wilayah NTA : {len(gdf_nta)} fitur (CRS: {gdf_nta.crs})")
print(f"  ✓ Stasiun Subway    : {len(gdf_subway)} fitur (CRS: {gdf_subway.crs})")
print(f"  ✓ Titik Sekolah     : {len(gdf_sekolah)} fitur (CRS: {gdf_sekolah.crs})")
print()

# =====================================================================
# LANGKAH 2: FILTER WILAYAH CHELSEA
# =====================================================================
print("[2/8] Memfilter wilayah Chelsea...")

# Kolom 'NTAName' pada data NTA NYC berisi nama wilayah
gdf_chelsea = gdf_nta[gdf_nta['NTAName'].str.contains('Chelsea', case=False, na=False)].copy()
print(f"  ✓ Wilayah ditemukan : {gdf_chelsea['NTAName'].tolist()}")
print()

# =====================================================================
# LANGKAH 3: REPROJECT SEMUA DATA KE CRS METRIK (EPSG:32618)
# =====================================================================
print("[3/8] Reproject CRS ke EPSG:32618 (UTM Zone 18N)...")

gdf_chelsea_utm = gdf_chelsea.to_crs(CRS_METRIK)
gdf_subway_utm  = gdf_subway.to_crs(CRS_METRIK)
gdf_sekolah_utm = gdf_sekolah.to_crs(CRS_METRIK)

print(f"  ✓ Chelsea : {gdf_chelsea.crs} → {CRS_METRIK}")
print(f"  ✓ Subway  : {gdf_subway.crs} → {CRS_METRIK}")
print(f"  ✓ Sekolah : {gdf_sekolah.crs} → {CRS_METRIK}")
print()

# =====================================================================
# LANGKAH 4: CLIP DATA KE WILAYAH CHELSEA
# =====================================================================
print("[4/8] Clip data ke batas wilayah Chelsea...")

gdf_subway_chelsea  = gpd.clip(gdf_subway_utm, gdf_chelsea_utm)
gdf_sekolah_chelsea = gpd.clip(gdf_sekolah_utm, gdf_chelsea_utm)

print(f"  ✓ Stasiun Subway di Chelsea : {len(gdf_subway_chelsea)} stasiun")
print(f"  ✓ Sekolah di Chelsea        : {len(gdf_sekolah_chelsea)} sekolah")

# Fallback: perluas batas jika tidak ada data ditemukan
if len(gdf_subway_chelsea) == 0:
    print("  ⚠ Memperluas pencarian subway +200m...")
    exp = gdf_chelsea_utm.copy()
    exp['geometry'] = exp.geometry.buffer(200)
    gdf_subway_chelsea = gpd.clip(gdf_subway_utm, exp)
    print(f"    ✓ Ditemukan: {len(gdf_subway_chelsea)} stasiun")

if len(gdf_sekolah_chelsea) == 0:
    print("  ⚠ Memperluas pencarian sekolah +200m...")
    exp = gdf_chelsea_utm.copy()
    exp['geometry'] = exp.geometry.buffer(200)
    gdf_sekolah_chelsea = gpd.clip(gdf_sekolah_utm, exp)
    print(f"    ✓ Ditemukan: {len(gdf_sekolah_chelsea)} sekolah")

# Cetak daftar fasilitas yang ditemukan
print(f"\n  📍 Stasiun Subway:")
for _, r in gdf_subway_chelsea.iterrows():
    print(f"     • {r['stop_name']} ({r['line']})")
print(f"\n  🏫 Sekolah:")
for _, r in gdf_sekolah_chelsea.iterrows():
    print(f"     • {r['Name']}")
print()

# =====================================================================
# LANGKAH 5: MULTI-RADIUS BUFFER + DISSOLVE + SPATIAL JOIN
# =====================================================================
print("[5/8] Analisis multi-radius Buffer + Dissolve + Spatial Join...")
print()

hasil_analisis = {}
buffer_layers  = {}

for radius in DAFTAR_RADIUS:
    print(f"  ── Radius {radius}m ──")

    # BUFFER: Buat area buffer di sekitar setiap stasiun subway
    gdf_buf = gdf_subway_chelsea.copy()
    gdf_buf['geometry'] = gdf_buf.geometry.buffer(radius)

    # DISSOLVE: Gabungkan semua buffer menjadi satu poligon
    gdf_dissolved = gdf_buf.dissolve().reset_index(drop=True)

    # SPATIAL JOIN (Intersect): Cek sekolah mana yang berada di dalam buffer
    joined = gpd.sjoin(
        gdf_sekolah_chelsea,
        gdf_dissolved[['geometry']],
        how='left',
        predicate='intersects'
    )
    flag = f'terjangkau_{radius}m'
    joined[flag] = joined['index_right'].notna()
    joined = joined.drop(columns=['index_right'])

    # Hitung statistik
    total   = len(gdf_sekolah_chelsea)
    akses   = int(joined[flag].sum())
    no_akses = total - akses
    pct     = (akses / total * 100) if total > 0 else 0

    print(f"    ✓ Terjangkau: {akses}/{total} ({pct:.1f}%)")

    hasil_analisis[radius] = {
        'total': total, 'terjangkau': akses, 'tidak': no_akses,
        'persen': pct, 'persen_tidak': 100 - pct,
        'data': joined, 'flag': flag,
    }
    buffer_layers[radius] = gdf_dissolved.to_crs(CRS_WGS84)

print()

# =====================================================================
# LANGKAH 6: CETAK STATISTIK LENGKAP DI TERMINAL
# =====================================================================
print("[6/8] Ringkasan Statistik:")
print()
print("  ╔" + "═" * 58 + "╗")
print("  ║" + " AKSESIBILITAS SEKOLAH - CHELSEA, NYC ".center(58) + "║")
print("  ╠" + "═" * 58 + "╣")
print("  ║" + f"  Subway: {len(gdf_subway_chelsea)} stasiun  |  Sekolah: {hasil_analisis[250]['total']} sekolah".ljust(58) + "║")
print("  ╠" + "═" * 58 + "╣")
print("  ║" + "  {:^8s} │ {:^10s} │ {:^10s} │ {:^10s}".format(
    "Radius", "Terjangkau", "Tidak", "% Akses").ljust(58) + "║")
print("  ║" + "  " + ("─" * 8 + "─┼─" + "─" * 10 + "─┼─" + "─" * 10 + "─┼─" + "─" * 10).ljust(56) + "║")
for radius in DAFTAR_RADIUS:
    d = hasil_analisis[radius]
    print("  ║" + "  {:^8s} │ {:^10d} │ {:^10d} │ {:^9.1f}%".format(
        f"{radius}m", d['terjangkau'], d['tidak'], d['persen']).ljust(58) + "║")
print("  ╚" + "═" * 58 + "╝")
print()

# =====================================================================
# LANGKAH 7: MEMBUAT PETA INTERAKTIF FOLIUM
# =====================================================================
print("[7/8] Membuat peta Folium...")

# Konversi data ke WGS84 untuk Folium
gdf_chelsea_wgs = gdf_chelsea_utm.to_crs(CRS_WGS84)
gdf_subway_wgs  = gdf_subway_chelsea.to_crs(CRS_WGS84)

# Hitung titik tengah Chelsea sebagai center peta
centroid = gdf_chelsea_wgs.geometry.union_all().centroid

# Buat peta dasar (tanpa tile default, tanpa zoom control bawaan)
peta = folium.Map(
    location=[centroid.y, centroid.x],
    zoom_start=15,
    tiles=None,
    control_scale=True,
    zoom_control=False  # Matikan zoom bawaan, akan di-re-add via JS di posisi kanan
)

# --- INJEKSI CSS: Pindahkan kontrol zoom ke kanan atas, tampil utuh ---
custom_map_css = """
<style>
    html, body { margin: 0; padding: 0; width: 100%; height: 100%; }

    /* Pindahkan kontainer zoom ke kanan atas */
    .leaflet-top.leaflet-left {
        left: auto !important;
        right: 10px !important;
        top: 55px !important;
        display: block !important;
    }

    /* Pastikan kotak kontrol zoom tampil utuh */
    .leaflet-control-zoom {
        display: block !important;
        margin: 0 !important;
        border: 2px solid rgba(0,0,0,0.2) !important;
        border-radius: 4px !important;
        box-shadow: 0 1px 5px rgba(0,0,0,0.15) !important;
        background: #fff !important;
    }
    .leaflet-control-zoom-in, .leaflet-control-zoom-out {
        display: block !important;
        width: 30px !important;
        height: 30px !important;
        line-height: 30px !important;
        font-size: 18px !important;
        text-align: center !important;
        text-decoration: none !important;
        color: #333 !important;
        background-color: #fff !important;
    }
    .leaflet-control-zoom-in {
        border-bottom: 1px solid #ccc !important;
    }
    .leaflet-control-zoom-in:hover, .leaflet-control-zoom-out:hover {
        background-color: #f4f4f4 !important;
    }
</style>
"""
peta.get_root().header.add_child(folium.Element(custom_map_css))

# Inject JS untuk menambahkan zoom control baru di posisi topleft
# (CSS di atas sudah memindahkannya ke sisi kanan)
zoom_js = """
<script>
    document.addEventListener('DOMContentLoaded', function() {
        setTimeout(function() {
            var maps = document.querySelectorAll('.folium-map');
            maps.forEach(function(mapEl) {
                var mapId = mapEl.id;
                if (window[mapId]) {
                    L.control.zoom({position: 'topleft'}).addTo(window[mapId]);
                }
            });
        }, 200);
    });
</script>
"""
peta.get_root().html.add_child(folium.Element(zoom_js))

# --- BASEMAP 1: CartoDB Positron (default/light) ---
folium.TileLayer(
    tiles='CartoDB positron',
    name='CartoDB Positron',
    control=True
).add_to(peta)

# --- BASEMAP 2: OpenStreetMap ---
folium.TileLayer(
    tiles='OpenStreetMap',
    name='OpenStreetMap',
    control=True
).add_to(peta)

# --- LAYER: Batas Wilayah Chelsea ---
layer_chelsea = folium.FeatureGroup(name='Batas Wilayah Chelsea', show=True)
folium.GeoJson(
    gdf_chelsea_wgs.to_json(),
    style_function=lambda x: {
        'fillColor': '#3B82F6',
        'color': '#2563EB',
        'weight': 2.5,
        'fillOpacity': 0.04,
        'dashArray': '8, 4'
    },
    tooltip=folium.GeoJsonTooltip(
        fields=['NTAName'], aliases=['Wilayah:'],
        style='font-size:12px; font-weight:bold;'
    )
).add_to(layer_chelsea)
layer_chelsea.add_to(peta)

# --- LAYER: Buffer Multi-Radius (dari terbesar ke terkecil agar overlap terlihat) ---
for radius in sorted(DAFTAR_RADIUS, reverse=True):
    w = WARNA_BUFFER[radius]
    layer_buf = folium.FeatureGroup(
        name=f'{w["nama"]}',
        show=(radius == RADIUS_REFERENSI)  # Hanya tampilkan 500m default
    )
    folium.GeoJson(
        buffer_layers[radius].to_json(),
        style_function=lambda x, warna=w: {
            'fillColor': warna['fill'],
            'color': warna['border'],
            'weight': 1.5,
            'fillOpacity': warna['opacity'],
        },
        tooltip=f"Area jangkauan {radius}m dari stasiun subway"
    ).add_to(layer_buf)
    layer_buf.add_to(peta)

# --- LAYER: Stasiun Subway (Marker biru dengan ikon kereta) ---
layer_subway = folium.FeatureGroup(name='Stasiun Subway', show=True)

for _, row in gdf_subway_wgs.iterrows():
    lat, lon = row.geometry.y, row.geometry.x
    popup_html = f"""
    <div style="font-family:'Segoe UI',sans-serif; min-width:220px; padding:6px;">
        <h4 style="margin:0 0 6px; color:#1E3A5F; border-bottom:2px solid #2563EB; padding-bottom:4px;">
            &#x1F687; {row['stop_name']}
        </h4>
        <table style="font-size:12px; width:100%;">
            <tr><td style="color:#64748B;">Line</td><td><b>{row['line']}</b></td></tr>
            <tr><td style="color:#64748B;">Route</td><td><b>{row.get('daytime_ro', 'N/A')}</b></td></tr>
            <tr><td style="color:#64748B;">Koordinat</td><td>{lat:.5f}, {lon:.5f}</td></tr>
        </table>
    </div>"""
    folium.Marker(
        location=[lat, lon],
        popup=folium.Popup(popup_html, max_width=300),
        tooltip=f"🚇 {row['stop_name']}",
        icon=folium.Icon(color='blue', icon='train', prefix='fa')
    ).add_to(layer_subway)
layer_subway.add_to(peta)

# --- LAYER: Sekolah (CircleMarker, Hijau = terjangkau, MERAH = tidak terjangkau) ---
data_ref = hasil_analisis[RADIUS_REFERENSI]
sekolah_ref_wgs = data_ref['data'].to_crs(CRS_WGS84)

# JITTERING: Tambahkan noise kecil pada koordinat agar titik yang bertumpuk terpencar
# Nilai noise ~0.0003 derajat ≈ sekitar 25-30 meter pergeseran visual
print("  ✓ Menerapkan jittering pada koordinat sekolah...")
n_sekolah = len(sekolah_ref_wgs)
jitter_lat = np.random.uniform(-0.0003, 0.0003, size=n_sekolah)
jitter_lon = np.random.uniform(-0.0003, 0.0003, size=n_sekolah)

layer_sekolah_akses = folium.FeatureGroup(name='Sekolah Terjangkau', show=True)
layer_sekolah_tidak = folium.FeatureGroup(name='Sekolah Tidak Terjangkau', show=True)

for i, (_, row) in enumerate(sekolah_ref_wgs.iterrows()):
    # Koordinat asli + noise jittering
    lat = row.geometry.y + jitter_lat[i]
    lon = row.geometry.x + jitter_lon[i]
    terjangkau = row[data_ref['flag']]

    # Hitung jarak ke subway terdekat (pakai koordinat asli, bukan yang di-jitter)
    pt_utm = gpd.GeoSeries([row.geometry], crs=CRS_WGS84).to_crs(CRS_METRIK).iloc[0]
    dists = gdf_subway_chelsea.geometry.distance(pt_utm)
    jarak_min = dists.min()
    idx_min = dists.idxmin()
    nama_terdekat = gdf_subway_chelsea.loc[idx_min, 'stop_name']

    # Warna: Hijau = terjangkau, MERAH = tidak terjangkau
    if terjangkau:
        warna, status, target = '#22C55E', 'TERJANGKAU', layer_sekolah_akses
        status_icon = '&#x2705;'
    else:
        warna, status, target = '#EF4444', 'TIDAK TERJANGKAU', layer_sekolah_tidak
        status_icon = '&#x274C;'

    popup_html = f"""
    <div style="font-family:'Segoe UI',sans-serif; min-width:240px; padding:6px;">
        <h4 style="margin:0 0 6px; color:#1E3A5F;
            border-bottom:2px solid {warna}; padding-bottom:4px;">
            &#x1F393; {row['Name']}
        </h4>
        <table style="font-size:12px; width:100%;">
            <tr><td style="color:#64748B;">Status ({RADIUS_REFERENSI}m)</td>
                <td><b style="color:{warna};">{status_icon} {status}</b></td></tr>
            <tr><td style="color:#64748B;">Subway Terdekat</td>
                <td><b>{nama_terdekat}</b></td></tr>
            <tr><td style="color:#64748B;">Jarak</td>
                <td><b>{jarak_min:.0f} meter</b></td></tr>
            <tr><td style="color:#64748B;">Koordinat</td>
                <td>{row.geometry.y:.5f}, {row.geometry.x:.5f}</td></tr>
        </table>
    </div>"""

    folium.CircleMarker(
        location=[lat, lon],
        radius=9,
        color=warna,
        fill=True,
        fill_color=warna,
        fill_opacity=0.85,
        weight=2,
        popup=folium.Popup(popup_html, max_width=320),
        tooltip=f"🎓 {row['Name']} | {jarak_min:.0f}m"
    ).add_to(target)

layer_sekolah_akses.add_to(peta)
layer_sekolah_tidak.add_to(peta)

# --- Layer Control (collapsed, posisi kanan atas) ---
folium.LayerControl(collapsed=True).add_to(peta)



print("  ✓ Peta Folium selesai dibuat.")
print()

# =====================================================================
# LANGKAH 8: MEMBANGUN DASHBOARD HTML SPLIT-SCREEN
# =====================================================================
print("[8/8] Membangun Dashboard HTML...")

# Render peta Folium menjadi string HTML, lalu encode base64 untuk iframe
map_html_str = peta.get_root().render()
map_b64 = base64.b64encode(map_html_str.encode('utf-8')).decode('utf-8')

# Siapkan data dinamis untuk sidebar
ref = hasil_analisis[RADIUS_REFERENSI]
total_sekolah  = ref['total']
jml_akses      = ref['terjangkau']
jml_tidak      = ref['tidak']
pct_akses      = ref['persen']
pct_tidak      = ref['persen_tidak']
total_subway   = len(gdf_subway_chelsea)

# Bangun baris tabel multi-radius secara dinamis
# Judul kolom lengkap: Radius Jalan Kaki | Sekolah Terjangkau | Di Luar Jangkauan | Persentase Layanan (%)
tabel_rows_html = ""
for radius in DAFTAR_RADIUS:
    d = hasil_analisis[radius]
    if d['persen'] >= 100:
        badge_cls = "badge badge-full"
    elif d['persen'] >= 70:
        badge_cls = "badge badge-high"
    else:
        badge_cls = "badge"
    row_cls = ' class="highlight"' if radius == RADIUS_REFERENSI else ''

    tabel_rows_html += f"""
                            <tr{row_cls}>
                                <td><strong>{radius}m</strong></td>
                                <td>{d['terjangkau']}</td>
                                <td>{d['tidak']}</td>
                                <td><span class="{badge_cls}">{d['persen']:.1f}%</span></td>
                            </tr>"""

# === TEMPLATE DASHBOARD HTML LENGKAP ===
dashboard_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dashboard Aksesibilitas Sekolah - Chelsea, NYC</title>
    <meta name="description" content="Analisis spasial aksesibilitas sekolah terhadap stasiun subway di Chelsea, New York City.">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        /* ===== RESET & BASE ===== */
        *, *::before, *::after {{ margin: 0; padding: 0; box-sizing: border-box; }}
        html, body {{ height: 100%; overflow: hidden; font-family: 'Inter', 'Segoe UI', -apple-system, sans-serif; background: #F0F2F5; }}

        /* ===== DASHBOARD LAYOUT (Flexbox split-screen) ===== */
        .dashboard {{ display: flex; height: 100vh; width: 100vw; }}

        /* ===== SIDEBAR (Panel Kiri ~32%) ===== */
        .sidebar {{
            width: 32%; min-width: 340px; max-width: 430px;
            height: 100vh; display: flex; flex-direction: column;
            background: #FBFCFD; border-right: 1px solid #E2E8F0;
            z-index: 10; flex-shrink: 0;
        }}

        /* Header sidebar: PUTIH minimalis & profesional */
        .sidebar-header {{
            background: #FFFFFF;
            color: #1F2937;
            padding: 22px 22px 18px;
            border-bottom: 1px solid #E5E7EB;
        }}
        .sidebar-header-top {{
            display: flex; align-items: center; gap: 12px;
            margin-bottom: 6px;
        }}
        .sidebar-header h1 {{
            font-size: 32px; font-weight: 800; line-height: 1.2;
            letter-spacing: -0.5px; color: #111827;
        }}
        .sidebar-header .location-row {{
            display: flex; align-items: center; gap: 6px;
            margin-top: 10px;
        }}
        .sidebar-header .location-badge {{
            display: inline-block; padding: 3px 10px;
            border-radius: 6px; font-size: 11px; font-weight: 600;
            background: #F3F4F6; color: #4B5563;
            border: 1px solid #E5E7EB;
        }}
        .sidebar-header .data-badges {{
            display: flex; gap: 6px; flex-wrap: wrap;
        }}
        .sidebar-header .data-badges .location-badge {{
            font-weight: 500;
        }}

        /* Konten sidebar yang bisa di-scroll */
        .sidebar-content {{
            flex: 1; overflow-y: auto; padding: 12px 14px;
            scrollbar-width: thin; scrollbar-color: #CBD5E1 transparent;
        }}
        .sidebar-content::-webkit-scrollbar {{ width: 5px; }}
        .sidebar-content::-webkit-scrollbar-thumb {{ background: #CBD5E1; border-radius: 10px; }}

        /* Card section dalam sidebar */
        .card {{
            background: #fff; border-radius: 10px; padding: 14px 16px;
            margin-bottom: 10px; box-shadow: 0 1px 2px rgba(0,0,0,0.04);
            border: 1px solid #E8ECF1;
        }}
        .card h3 {{
            font-size: 11px; font-weight: 700; color: #374151;
            text-transform: uppercase; letter-spacing: 0.5px;
            margin-bottom: 10px; padding-bottom: 7px;
            border-bottom: 3px solid #007BFF;
            display: flex; align-items: center; gap: 6px;
        }}
        .card h3 .icon {{ font-size: 13px; }}

        /* ===== LEGENDA ===== */
        .legend-item {{
            display: flex; align-items: center; gap: 10px;
            padding: 3.5px 0; font-size: 12.5px; color: #374151;
        }}
        .legend-dot {{
            width: 13px; height: 13px; border-radius: 50%;
            flex-shrink: 0; display: inline-block;
            border: 1.5px solid rgba(0,0,0,0.08);
        }}
        .legend-rect {{
            width: 20px; height: 12px; border-radius: 3px;
            flex-shrink: 0; display: inline-block;
        }}
        .legend-line {{
            width: 20px; height: 0; border-top: 2.5px dashed;
            flex-shrink: 0; display: inline-block;
        }}
        .legend-marker {{
            width: 16px; height: 16px; border-radius: 50% 50% 50% 0;
            transform: rotate(-45deg); flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
        }}
        .legend-marker span {{
            transform: rotate(45deg); font-size: 8px; color: #fff;
        }}

        /* ===== PIE CHART ===== */
        .chart-wrap {{
            display: flex; align-items: center; justify-content: center;
            margin: 2px 0 10px;
        }}
        .chart-box {{ width: 150px; height: 150px; flex-shrink: 0; }}

        /* Stat cards di bawah pie chart */
        .stats-row {{ display: flex; gap: 8px; }}
        .stat-card {{
            flex: 1; text-align: center; padding: 10px 6px;
            border-radius: 8px;
        }}
        .stat-card.green {{ background: #F0FDF4; border: 1px solid #BBF7D0; }}
        .stat-card.red   {{ background: #FEF2F2; border: 1px solid #FECACA; }}
        .stat-num {{
            display: block; font-size: 26px; font-weight: 800; line-height: 1;
        }}
        .stat-card.green .stat-num {{ color: #16A34A; }}
        .stat-card.red   .stat-num {{ color: #DC2626; }}
        .stat-lbl {{
            display: block; font-size: 10.5px; color: #64748B;
            margin-top: 3px; font-weight: 500;
        }}

        /* ===== TABEL MULTI-RADIUS ===== */
        .radius-table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
        .radius-table th {{
            background: #F9FAFB; padding: 7px 6px; text-align: center;
            font-weight: 600; color: #4B5563; font-size: 10px;
            text-transform: uppercase; letter-spacing: 0.3px;
            border-bottom: 1.5px solid #E5E7EB;
        }}
        .radius-table td {{
            padding: 8px 6px; text-align: center;
            border-bottom: 1px solid #F3F4F6; color: #374151;
        }}
        .radius-table tr.highlight {{ background: #EFF6FF; }}
        .radius-table tr:hover {{ background: #F9FAFB; }}

        /* Badge persentase */
        .badge {{
            display: inline-block; padding: 2px 8px; border-radius: 10px;
            font-size: 11px; font-weight: 700;
            background: #FEF3C7; color: #92400E;
        }}
        .badge-high {{ background: #D1FAE5; color: #065F46; }}
        .badge-full {{ background: #059669; color: #fff; }}

        /* ===== FOOTER INFO ===== */
        .footer-info {{
            background: #FBFCFD !important;
            border: 1px solid #E5E7EB !important;
            box-shadow: none !important;
        }}
        .footer-info p {{
            font-size: 10.5px; color: #9CA3AF; line-height: 1.6;
        }}

        /* ===== PETA (Panel Kanan ~68%) ===== */
        .map-panel {{ flex: 1; height: 100vh; position: relative; }}
        .map-panel iframe {{
            width: 100%; height: 100%; border: none; display: block;
        }}
    </style>
</head>
<body>
    <div class="dashboard">
        <!-- ============ SIDEBAR (PANEL KIRI) ============ -->
        <aside class="sidebar">
            <div class="sidebar-header">
                <div class="sidebar-header-top">
                    <div>
                        <h1>Aksesibilitas Sekolah terhadap Stasiun Subway</h1>
                    </div>
                </div>
                <div class="location-row">
                    <div class="data-badges">
                        <span class="location-badge">&#x1F4CD; Chelsea, New York City</span>
                        <span class="location-badge">{total_subway} Subway</span>
                        <span class="location-badge">{total_sekolah} Sekolah</span>
                    </div>
                </div>
            </div>

            <div class="sidebar-content">

                <!-- CARD: Legenda Peta -->
                <div class="card">
                    <h3><span class="icon">&#x1F5FA;</span> Legenda Peta</h3>
                    <div class="legend-item">
                        <div class="legend-marker" style="background:#2563EB;">
                            <span>&#x1F683;</span>
                        </div>
                        <span>Stasiun Subway</span>
                    </div>
                    <div class="legend-item">
                        <span class="legend-dot" style="background:#22C55E; border-color: #16A34A;"></span>
                        <span>Sekolah Terjangkau (dalam buffer)</span>
                    </div>
                    <div class="legend-item">
                        <span class="legend-dot" style="background:#EF4444; border-color: #DC2626;"></span>
                        <span>Sekolah Tidak Terjangkau</span>
                    </div>
                    <div class="legend-item">
                        <span class="legend-rect" style="background:rgba(66,165,245,0.3); border:1px solid #42A5F5;"></span>
                        <span>Area Buffer Subway</span>
                    </div>
                    <div class="legend-item">
                        <span class="legend-line" style="border-color:#2563EB;"></span>
                        <span>Batas Wilayah Chelsea</span>
                    </div>
                </div>

                <!-- CARD: Komposisi & Statistik + Pie Chart -->
                <div class="card">
                    <h3><span class="icon">&#x1F4CA;</span> Komposisi &amp; Statistik</h3>
                    <p style="font-size:11px; color:#9CA3AF; margin-bottom:6px; text-align:center;">
                        Radius referensi: <strong style="color:#374151;">{RADIUS_REFERENSI}m</strong>
                    </p>

                    <div class="chart-wrap">
                        <div class="chart-box">
                            <canvas id="pieChart"></canvas>
                        </div>
                    </div>

                    <div class="stats-row">
                        <div class="stat-card green">
                            <span class="stat-num">{jml_akses}</span>
                            <span class="stat-lbl">Terjangkau ({pct_akses:.1f}%)</span>
                        </div>
                        <div class="stat-card red">
                            <span class="stat-num">{jml_tidak}</span>
                            <span class="stat-lbl">Tidak Terjangkau ({pct_tidak:.1f}%)</span>
                        </div>
                    </div>
                </div>

                <!-- CARD: Multi-Radius Analisis -->
                <div class="card">
                    <h3><span class="icon">&#x1F4D0;</span> Analisis Multi-Radius</h3>
                    <table class="radius-table">
                        <thead>
                            <tr>
                                <th>Radius Jalan Kaki</th>
                                <th>Sekolah Terjangkau</th>
                                <th>Di Luar Jangkauan</th>
                                <th>Persentase Layanan (%)</th>
                            </tr>
                        </thead>
                        <tbody>{tabel_rows_html}
                        </tbody>
                    </table>
                </div>

                <!-- CARD: Info Proyek -->
                <div class="card footer-info">
                    <p>&#x1F30D; <strong>CRS:</strong> EPSG:32618 (UTM Zone 18N)</p>
                    <p>&#x1F4C5; <strong>Sumber:</strong> NYC Open Data &bull; MTA GTFS</p>
                    <p>&#x2699;&#xFE0F; <strong>Tools:</strong> GeoPandas &bull; Folium &bull; Chart.js</p>
                </div>
            </div>
        </aside>

        <!-- ============ PETA (PANEL KANAN) ============ -->
        <main class="map-panel">
            <iframe src="data:text/html;charset=utf-8;base64,{map_b64}"
                    title="Peta Aksesibilitas Chelsea"></iframe>
        </main>
    </div>

    <!-- ============ CHART.JS: Pie Chart (Doughnut) ============ -->
    <script>
        // Plugin kustom: tampilkan angka total di tengah doughnut
        const centerTextPlugin = {{
            id: 'centerText',
            beforeDraw(chart) {{
                const {{ ctx, width, height }} = chart;
                ctx.save();
                ctx.font = "800 26px 'Inter', sans-serif";
                ctx.fillStyle = '#1F2937';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText('{total_sekolah}', width / 2, height / 2 - 8);
                ctx.font = "500 10px 'Inter', sans-serif";
                ctx.fillStyle = '#9CA3AF';
                ctx.fillText('Total Sekolah', width / 2, height / 2 + 12);
                ctx.restore();
            }}
        }};

        const ctx = document.getElementById('pieChart').getContext('2d');
        new Chart(ctx, {{
            type: 'doughnut',
            data: {{
                labels: ['Terjangkau ({RADIUS_REFERENSI}m)', 'Tidak Terjangkau'],
                datasets: [{{
                    data: [{jml_akses}, {jml_tidak}],
                    backgroundColor: ['#22C55E', '#EF4444'],
                    borderWidth: 0,
                    hoverOffset: 6,
                    borderRadius: 4,
                    spacing: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: true,
                cutout: '62%',
                plugins: {{
                    legend: {{ display: false }},
                    tooltip: {{
                        backgroundColor: '#1F2937',
                        titleFont: {{ family: "'Inter', sans-serif", size: 12, weight: '600' }},
                        bodyFont: {{ family: "'Inter', sans-serif", size: 11 }},
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {{
                            label: function(context) {{
                                const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                const pct = ((context.parsed / total) * 100).toFixed(1);
                                return context.label + ': ' + context.parsed + ' (' + pct + '%)';
                            }}
                        }}
                    }}
                }}
            }},
            plugins: [centerTextPlugin]
        }});
    </script>
</body>
</html>"""

# Simpan dashboard ke file HTML
output_path = os.path.join(BASE_DIR, "Dashboard_Aksesibilitas_Chelsea.html")
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(dashboard_html)

print(f"  ✓ Dashboard disimpan: {output_path}")
print()
print("=" * 70)
print("  ✅ DASHBOARD SELESAI!")
print("=" * 70)
print(f"  📂 File: {output_path}")
print("=" * 70)

# Buka dashboard di browser secara otomatis
webbrowser.open('file://' + os.path.abspath(output_path))
print("\n  🌐 Dashboard telah dibuka di browser.")
print()
