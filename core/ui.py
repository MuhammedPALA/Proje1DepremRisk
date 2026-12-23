"""
Proje 1 - Modern Komuta Merkezi UI & Tasarım Sistemi (2026 SaaS / GovTech)
Tüm 6 sayfa için ortak tipografi, Hero Banner, KPI kartları, bölüm başlıkları
ve global Plotly grafik temasını sağlar.
"""
from html import escape
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


def register_modern_plotly_theme():
    """Tüm Plotly grafiklerine otomatik uygulanan modern, temiz SaaS/Komuta Merkezi teması."""
    pio.templates["afetradar_modern"] = go.layout.Template(
        layout=go.Layout(
            font=dict(
                family="Plus Jakarta Sans, Inter, -apple-system, BlinkMacSystemFont, sans-serif",
                color="#0F172A",
                size=12,
            ),
            title=dict(
                font=dict(size=15, color="#0F172A", family="Plus Jakarta Sans, Inter, sans-serif"),
                x=0.01,
                xanchor="left",
            ),
            paper_bgcolor="rgba(255,255,255,0)",
            plot_bgcolor="rgba(248,250,252,0.65)",
            xaxis=dict(
                gridcolor="#E2E8F0",
                gridwidth=1,
                zerolinecolor="#CBD5E1",
                linecolor="#CBD5E1",
                tickfont=dict(color="#475569", size=11),
                title_font=dict(color="#334155", size=12),
            ),
            yaxis=dict(
                gridcolor="#E2E8F0",
                gridwidth=1,
                zerolinecolor="#CBD5E1",
                linecolor="#CBD5E1",
                tickfont=dict(color="#475569", size=11),
                title_font=dict(color="#334155", size=12),
            ),
            hoverlabel=dict(
                bgcolor="#0F172A",
                bordercolor="#334155",
                font=dict(color="#F8FAFC", size=12, family="Plus Jakarta Sans, sans-serif"),
            ),
            margin=dict(l=16, r=16, t=48, b=24),
            colorway=["#DC2626", "#2563EB", "#EA580C", "#0D9488", "#7C3AED", "#CA8A04"],
        )
    )
    pio.templates.default = "plotly_white+afetradar_modern"


def inject_modern_css():
    """Tüm sayfalardaki Streamlit bileşenlerini modern kart, hap menü ve cam efektli tasarıma yükseltir."""
    register_modern_plotly_theme()
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }
        .block-container {
            padding-top: 1.35rem !important;
            padding-bottom: 4.5rem !important;
            max-width: 1440px !important;
        }

        /* -------- KOMUTA MERKEZİ HERO BANNER -------- */
        .hero-shell {
            background: radial-gradient(circle at 88% 18%, rgba(220, 38, 38, 0.28) 0%, transparent 45%),
                        radial-gradient(circle at 12% 85%, rgba(37, 99, 235, 0.22) 0%, transparent 48%),
                        linear-gradient(135deg, #0B1120 0%, #131C31 58%, #1E1B2E 100%);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 20px;
            padding: 22px 26px;
            margin-bottom: 14px;
            color: #F8FAFC;
            box-shadow: 0 12px 32px -6px rgba(15, 23, 42, 0.28);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
        }
        .hero-left { flex: 1 1 520px; }
        .hero-live-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(52, 211, 153, 0.38);
            color: #6EE7B7;
            font-size: 0.73rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            padding: 4px 11px;
            border-radius: 999px;
            margin-bottom: 8px;
        }
        .hero-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
            box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.25);
            animation: pulseDot 2s infinite;
        }
        @keyframes pulseDot {
            0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.55); }
            70% { box-shadow: 0 0 0 7px rgba(16, 185, 129, 0); }
            100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
        }
        .hero-title {
            font-size: 1.72rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #FFFFFF;
            margin: 0 0 6px 0;
            line-height: 1.22;
        }
        .hero-sub {
            font-size: 0.87rem;
            color: #CBD5E1;
            margin: 0;
            line-height: 1.45;
        }
        .hero-badges {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-top: 11px;
        }
        .hero-tag {
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.14);
            color: #E2E8F0;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 3px 10px;
            border-radius: 8px;
        }
        .hero-right {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        .hero-stat-box {
            background: rgba(15, 23, 42, 0.58);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 10px 15px;
            min-width: 122px;
            text-align: right;
            backdrop-filter: blur(8px);
        }
        .hero-stat-val {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.22rem;
            font-weight: 700;
            color: #FFFFFF;
        }
        .hero-stat-lbl {
            font-size: 0.72rem;
            color: #94A3B8;
            margin-top: 2px;
        }

        /* -------- ÜST HAP (PILL) NAVİGASYON BARI -------- */
        .st-key-top_nav_bar {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 6px 8px;
            margin-bottom: 14px;
            box-shadow: 0 4px 16px -4px rgba(15, 23, 42, 0.06);
        }
        .st-key-top_nav_bar button[kind="primary"] {
            background: linear-gradient(135deg, #DC2626 0%, #991B1B 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 11px !important;
            font-weight: 700 !important;
            box-shadow: 0 4px 12px rgba(220, 38, 38, 0.28) !important;
            transition: all 0.16s ease !important;
        }
        .st-key-top_nav_bar button[kind="secondary"] {
            background: transparent !important;
            color: #334155 !important;
            border: 1px solid transparent !important;
            border-radius: 11px !important;
            font-weight: 600 !important;
            transition: all 0.16s ease !important;
        }
        .st-key-top_nav_bar button[kind="secondary"]:hover {
            background: #F1F5F9 !important;
            color: #0F172A !important;
            border-color: #CBD5E1 !important;
        }

        /* -------- ÖZEL KPI METRİK KARTLARI -------- */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 14px 16px;
            position: relative;
            overflow: hidden;
            box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.05);
            transition: transform 0.16s ease, box-shadow 0.16s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 22px -6px rgba(15, 23, 42, 0.10);
        }
        .kpi-accent {
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 4px;
        }
        .kpi-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }
        .kpi-icon {
            width: 30px;
            height: 30px;
            border-radius: 9px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.95rem;
        }
        .kpi-value {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.48rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.75rem;
            font-weight: 600;
            color: #475569;
            margin-top: 4px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        /* -------- BÖLÜM BAŞLIĞI (SECTION HEADER) -------- */
        .sec-hdr {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 12px;
            margin: 18px 0 10px 0;
            padding: 12px 16px;
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #DC2626;
            border-radius: 14px;
            box-shadow: 0 2px 10px -3px rgba(15, 23, 42, 0.04);
        }
        .sec-hdr-title {
            font-size: 1.08rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .sec-hdr-sub {
            font-size: 0.82rem;
            color: #64748B;
            margin: 3px 0 0 0;
        }
        .sec-hdr-badge {
            background: #FEF2F2;
            color: #B91C1C;
            border: 1px solid #FECACA;
            font-size: 0.73rem;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 999px;
            white-space: nowrap;
        }

        /* -------- GLOBAL STREAMLIT BİLEŞEN YÜKSELTMELERİ -------- */
        div[data-testid="metric-container"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-top: 3px solid #DC2626 !important;
            padding: 13px 16px !important;
            border-radius: 14px !important;
            box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.05) !important;
            transition: transform 0.15s ease !important;
        }
        div[data-testid="metric-container"]:hover {
            transform: translateY(-2px) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 16px !important;
            padding: 16px !important;
            box-shadow: 0 4px 18px -4px rgba(15, 23, 42, 0.05) !important;
        }
        div[data-testid="stExpander"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 16px !important;
            box-shadow: 0 3px 12px -3px rgba(15, 23, 42, 0.04) !important;
            overflow: hidden !important;
        }
        div[data-testid="stDataFrame"], iframe {
            border-radius: 14px !important;
            border: 1px solid #E2E8F0 !important;
            box-shadow: 0 4px 16px -4px rgba(15, 23, 42, 0.05) !important;
        }
        div[data-testid="stPlotlyChart"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 8px 10px 4px 10px;
            box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.04);
        }
        button[data-baseweb="tab"] {
            font-weight: 700 !important;
            font-size: 0.88rem !important;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 6px 12px;
            gap: 10px;
            box-shadow: 0 2px 10px -3px rgba(15, 23, 42, 0.04);
        }
        .brief-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 12px;
            margin-bottom: 14px;
        }
        .brief-box {
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 14px 16px;
            box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.05);
        }
        .brief-tag {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 3px 9px;
            border-radius: 999px;
            margin-bottom: 8px;
        }
        .brief-main {
            font-size: 0.93rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.4;
        }
        .brief-meta {
            font-size: 0.8rem;
            color: #475569;
            margin-top: 4px;
            line-height: 1.4;
        }
        section[data-testid="stSidebar"] {
            background: #FFFFFF !important;
            border-right: 1px solid #E2E8F0 !important;
        }
        .info-card {
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            border-left: 4px solid #2563EB;
            padding: 13px 16px;
            border-radius: 12px;
            font-size: 0.88rem;
            color: #1E293B;
            margin-top: 10px;
        }
        .warn-card {
            background: #FEF2F2;
            border: 1px solid #FECACA;
            border-left: 4px solid #DC2626;
            padding: 13px 16px;
            border-radius: 12px;
            font-size: 0.88rem;
            color: #7F1D1D;
            margin-top: 10px;
        }

        /* -------- SAĞ ALT YÜZEN CHATBOT BALONU -------- */
        .st-key-floating_chat_wrap {
            position: fixed !important;
            bottom: 68px !important;
            right: 20px !important;
            z-index: 2147483647 !important;
            width: auto !important;
        }
        .st-key-floating_chat_wrap button[data-testid="stPopoverButton"] {
            border-radius: 999px !important;
            background: linear-gradient(135deg, #DC2626 0%, #0F172A 100%) !important;
            color: #FFFFFF !important;
            border: 2px solid rgba(255,255,255,0.92) !important;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.36) !important;
            padding: 0.58rem 1.2rem !important;
            font-weight: 700 !important;
            font-size: 0.92rem !important;
            transition: transform 0.15s ease !important;
        }
        .st-key-floating_chat_wrap button[data-testid="stPopoverButton"]:hover {
            transform: scale(1.05) !important;
        }
        div[data-testid="stPopoverBody"] {
            width: min(395px, 92vw) !important;
            max-height: 75vh !important;
            border-radius: 18px !important;
            border: 1px solid #CBD5E1 !important;
            box-shadow: 0 18px 42px rgba(15, 23, 42, 0.26) !important;
        }

        @media (max-width: 768px) {
            .hero-shell { padding: 16px 18px; border-radius: 16px; }
            .hero-title { font-size: 1.25rem !important; }
            .hero-sub { font-size: 0.78rem !important; }
            .kpi-grid { grid-template-columns: repeat(2, 1fr); gap: 8px; }
            .kpi-value { font-size: 1.2rem; }
            div[data-testid="stHorizontalBlock"] { gap: 0.4rem !important; }
            .st-key-floating_chat_wrap { bottom: 62px !important; right: 14px !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_banner(son_guncelleme: str, toplam_kayit: int, konsensus_sayisi: int):
    """Koyu lacivert degrade Komuta Merkezi üst başlık kartı."""
    st.markdown(
        f"""
        <div class="hero-shell">
          <div class="hero-left">
            <div class="hero-live-pill"><span class="hero-dot"></span> CANLI İZLEME · 4 KURUM KONSENSÜS</div>
            <h1 class="hero-title">Türkiye Çoklu Afet ve Sismik Karar Destek Merkezi</h1>
            <p class="hero-sub">Gerçek zamanlı deprem çapraz doğrulaması, 983 GEM/MTA diri fay analizi, TBDY-2018 zemin simülasyonu ve 81 il MeteoUYARI &amp; hava kalitesi izleme platformu.</p>
            <div class="hero-badges">
              <span class="hero-tag">📡 AFAD · Kandilli · EMSC · USGS</span>
              <span class="hero-tag">🏗️ TBDY-2018 &amp; Akkar–Kale GMPE</span>
              <span class="hero-tag">🚨 TAMP 23 Çalışma Grubu</span>
              <span class="hero-tag">🛡️ CAP v1.2 &amp; OGC TUCBS</span>
            </div>
          </div>
          <div class="hero-right">
            <div class="hero-stat-box">
              <div class="hero-stat-val">{toplam_kayit:,}</div>
              <div class="hero-stat-lbl">Aktif Katalog</div>
            </div>
            <div class="hero-stat-box">
              <div class="hero-stat-val">{konsensus_sayisi:,}</div>
              <div class="hero-stat-lbl">Çoklu Kurum Teyidi</div>
            </div>
            <div class="hero-stat-box">
              <div class="hero-stat-val" style="font-size:0.95rem;">{escape(son_guncelleme)}</div>
              <div class="hero-stat-lbl">Son Senkronizasyon</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(cards: list[dict]):
    """
    Modern renk şeritli ve ikonlu KPI kart ızgarası.
    Her eleman: {"label": str, "value": str, "sub": str, "icon": str, "color": "#DC2626", "bg": "#FEF2F2"}
    """
    parts = ['<div class="kpi-grid">']
    for c in cards:
        col = c.get("color", "#2563EB")
        bg = c.get("bg", "#EFF6FF")
        lbl = escape(str(c.get("label", "")))
        val = escape(str(c.get("value", "-")))
        sub = escape(str(c.get("sub", "")))
        ico = escape(str(c.get("icon", "📊")))
        parts.append(
            f'<div class="kpi-card">'
            f'<div class="kpi-accent" style="background:{col};"></div>'
            f'<div class="kpi-top"><span class="kpi-label">{lbl}</span>'
            f'<span class="kpi-icon" style="background:{bg};color:{col};">{ico}</span></div>'
            f'<div class="kpi-value">{val}</div>'
            f'<div class="kpi-sub">{sub}</div>'
            f'</div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def section_header(icon: str, title: str, subtitle: str = "", badge: str = "", accent: str = "#DC2626"):
    """Tüm sayfalarda düz st.subheader yerine kullanılan modern kart tipi bölüm başlığı."""
    badge_html = f'<span class="sec-hdr-badge">{escape(badge)}</span>' if badge else ""
    sub_html = f'<p class="sec-hdr-sub">{escape(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f"""
        <div class="sec-hdr" style="border-left-color:{accent};">
          <div>
            <h3 class="sec-hdr-title"><span>{escape(icon)}</span> {escape(title)}</h3>
            {sub_html}
          </div>
          {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
