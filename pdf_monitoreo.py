# -*- coding: utf-8 -*-
"""
Reporte en formato "Monitoreo Tarjetas 9:16" (1080 x 1920 px):
Diseño ejecutivo moderno estilo tarjetas para WhatsApp / lectura móvil:
- Página 1: Encabezado azul marino con ventana y cierre, 3 KPIs (Convocatorias,
  Reclamos relevantes, Otras actividades) y tarjetas "Vigentes" con bordes de color.
- Páginas 2..N: Fichas detalladas por hecho (pill de estado, título, tarjeta
  estructurada Qué pasó / Dónde / Quiénes / Reclamo / Fuente, tarjeta visual con
  captura y botón "Link de la publicación ↗", y lista "Otras publicaciones" con
  badges de red).
- Cierre: Tabla "Otros" agrupada en PRÓXIMAS / EN CURSO y REALIZADAS.

Se activa con TERMOMETRO_FORMATO_PDF=monitoreo (predeterminado).
"""

import html as html_lib
import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from database import get_conn
from config_pba import es_url_publicacion_valida, quitar_prefijo_medio, texto_sin_comentarios
from pdf_service import (
    agrupar_con_contexto,
    clasificar_descartes_y_vigentes,
    imagen_de_hecho,
    imagen_embebida,
    recortar_texto_limpio,
    resumen_repercusion,
    seleccionar_hechos_tabla,
)
from pdf_fichas import _tipo, _peso_fuentes, _ORDEN_TIPOS, _red, _imagenes

def _quien(it: Dict[str, Any]) -> str:
    return (it.get("autor") or it.get("fuente") or "Publicación").strip()

def _fecha_corta(it: Dict[str, Any], ahora: datetime) -> str:
    raw = (it.get("fecha_publicacion") or it.get("fecha_deteccion") or "").strip()
    if raw:
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return dt.strftime("%d/%m %H:%M")
        except Exception:
            return raw[:16]
    return ahora.strftime("%d/%m %H:%M")

MAX_DETALLES = int(os.getenv("TERMOMETRO_MAX_FICHAS", "6"))

CSS_MONITOREO = """
@page { size: 1080px 1920px; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { background: #FFFFFF; }
body {
  font-family: "Segoe UI", Inter, "Helvetica Neue", Arial, sans-serif;
  color: #111827;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.page {
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  position: relative;
  page-break-after: always;
  break-after: page;
  background: #FFFFFF;
}
.page:last-child { page-break-after: auto; break-after: auto; }

/* ---- PORTADA HEADER ---- */
.hero {
  background: linear-gradient(135deg, #121A2B 0%, #1C2740 100%);
  color: #FFFFFF;
  padding: 66px 72px 54px;
  border-bottom: 10px solid #DC2626;
}
.hero-kicker {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: 3.5px;
  text-transform: uppercase;
  color: #CBD5E1;
  margin-bottom: 22px;
}
.hero-kicker::before {
  content: "";
  display: inline-block;
  width: 34px;
  height: 4px;
  background: #EF4444;
  border-radius: 2px;
}
.hero h1 {
  font-size: 62px;
  line-height: 1.08;
  font-weight: 800;
  letter-spacing: -1px;
  margin-bottom: 34px;
}
.hero-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
}
.hero-pill {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  background: rgba(255, 255, 255, 0.09);
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  padding: 12px 24px;
  font-size: 23px;
  color: #E2E8F0;
}
.hero-pill strong { color: #FFFFFF; font-weight: 700; }
.pdot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  display: inline-block;
  flex: none;
}
.pdot.red { background: #EF4444; }
.pdot.blue { background: #38BDF8; }
.pdot.amber { background: #F59E0B; }

/* ---- BODY CONTAINER ---- */
.wrap {
  padding: 48px 72px 60px;
}
.wrap-detail {
  padding: 58px 72px 60px;
}

/* ---- KPI GRID ---- */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 24px;
  margin-bottom: 52px;
}
.kpi-card {
  border-radius: 20px;
  padding: 26px 28px 28px;
  border: 1.5px solid transparent;
}
.kpi-card.red { background: #FFF5F5; border-color: #FECACA; }
.kpi-card.amber { background: #FEFCE8; border-color: #FDE68A; }
.kpi-card.blue { background: #F0F9FF; border-color: #BAE6FD; }
.kpi-num {
  font-size: 54px;
  font-weight: 800;
  line-height: 1;
  margin-bottom: 12px;
}
.kpi-card.red .kpi-num { color: #DC2626; }
.kpi-card.amber .kpi-num { color: #D97706; }
.kpi-card.blue .kpi-num { color: #0284C7; }
.kpi-lbl {
  font-size: 22px;
  line-height: 1.3;
  color: #374151;
  font-weight: 500;
}

/* ---- SECTION TITLE ---- */
.sec-title {
  display: flex;
  align-items: center;
  gap: 20px;
  font-size: 38px;
  font-weight: 800;
  color: #0F172A;
  margin-bottom: 28px;
}
.sec-title::after {
  content: "";
  flex: 1;
  height: 2px;
  background: #E5E7EB;
}

/* ---- VIGENTES CARDS (PORTADA) ---- */
.vcard {
  background: #FFFFFF;
  border: 1.5px solid #E5E7EB;
  border-left: 9px solid #64748B;
  border-radius: 20px;
  padding: 28px 32px;
  margin-bottom: 24px;
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
}
.vcard.red { border-left-color: #DC2626; }
.vcard.amber { border-left-color: #D97706; }
.vcard.blue { border-left-color: #0284C7; }

.vcard-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 18px;
  margin-bottom: 14px;
}
.vcard-title {
  font-size: 29px;
  font-weight: 800;
  line-height: 1.24;
  color: #0F172A;
}
.vbadge {
  flex: none;
  font-size: 18px;
  font-weight: 800;
  letter-spacing: 1px;
  text-transform: uppercase;
  padding: 7px 16px;
  border-radius: 999px;
}
.vbadge.red { background: #FEE2E2; color: #B91C1C; }
.vbadge.amber { background: #FEF3C7; color: #B45309; }
.vbadge.blue { background: #E0F2FE; color: #0369A1; }

.vcard-desc {
  font-size: 24px;
  line-height: 1.44;
  color: #374151;
}
.hl-red { color: #DC2626; font-weight: 700; }

/* ---- DETAIL PAGE ---- */
.top-pill {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 10px 22px;
  border-radius: 999px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: 1.2px;
  text-transform: uppercase;
  margin-bottom: 22px;
}
.top-pill.red { background: #FEE2E2; color: #B91C1C; }
.top-pill.amber { background: #FEF3C7; color: #B45309; }
.top-pill.blue { background: #E0F2FE; color: #0369A1; }

.detail-h1 {
  font-size: 48px;
  font-weight: 800;
  line-height: 1.12;
  color: #0F172A;
  letter-spacing: -0.6px;
  margin-bottom: 28px;
}
.detail-box {
  background: #F8FAFC;
  border: 1.5px solid #E2E8F0;
  border-left: 9px solid #DC2626;
  border-radius: 20px;
  padding: 30px 34px;
  margin-bottom: 34px;
}
.detail-box.amber { border-left-color: #D97706; }
.detail-box.blue { border-left-color: #0284C7; }
.detail-box p {
  font-size: 25px;
  line-height: 1.44;
  color: #1F2937;
  margin-bottom: 14px;
}
.detail-box p:last-child { margin-bottom: 0; }
.detail-box strong { color: #0F172A; font-weight: 700; }

/* ---- MEDIA CARDS ---- */
.media-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 26px;
  margin-bottom: 36px;
}
.media-single {
  max-width: 720px;
  margin: 0 auto 36px;
}
.mcard {
  background: #FFFFFF;
  border: 1.5px solid #E5E7EB;
  border-radius: 20px;
  padding: 20px 20px 24px;
  text-align: center;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
}
.mcard img {
  display: block;
  width: 100%;
  max-height: 480px;
  object-fit: cover;
  border-radius: 14px;
  border: 1px solid #E5E7EB;
  margin-bottom: 20px;
}
.media-single .mcard img {
  max-height: 520px;
  object-fit: contain;
  background: #F8FAFC;
}
.btn-link {
  display: inline-block;
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
  border-radius: 999px;
  padding: 11px 28px;
  font-size: 22px;
  font-weight: 700;
  text-decoration: none;
  margin-bottom: 14px;
}
.mcard-cap {
  font-size: 21px;
  line-height: 1.38;
  color: #64748B;
}

/* ---- OTRAS PUBLICACIONES ---- */
.sub-h2 {
  font-size: 31px;
  font-weight: 800;
  color: #0F172A;
  margin-bottom: 18px;
}
.pub-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.pub-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  background: #F8FAFC;
  border: 1.5px solid #E2E8F0;
  border-radius: 14px;
  padding: 16px 20px;
  font-size: 21px;
  line-height: 1.4;
  color: #334155;
}
.net-tag {
  flex: none;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: 0.8px;
  text-transform: uppercase;
  padding: 5px 12px;
  border-radius: 8px;
  margin-top: 2px;
}
.net-tag.fb { background: #DBEAFE; color: #1D4ED8; }
.net-tag.x { background: #E2E8F0; color: #0F172A; }
.net-tag.ig { background: #FCE7F3; color: #BE185D; }
.net-tag.news { background: #DCFCE7; color: #15803D; }
.pub-row a {
  color: #2563EB;
  text-decoration: none;
  font-weight: 600;
  word-break: break-all;
}

/* ---- TABLA OTROS ---- */
.otros-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  border: 1.5px solid #E2E8F0;
  border-radius: 18px;
  overflow: hidden;
  margin-top: 14px;
}
.otros-table thead th {
  background: #141D2F;
  color: #FFFFFF;
  font-size: 21px;
  font-weight: 700;
  text-align: left;
  padding: 18px 20px;
}
.otros-table tr.grp-row td {
  background: #F1F5F9;
  color: #475569;
  font-size: 18px;
  font-weight: 800;
  letter-spacing: 1.2px;
  text-transform: uppercase;
  padding: 12px 20px;
  border-top: 1px solid #E2E8F0;
  border-bottom: 1px solid #E2E8F0;
}
.otros-table tbody td {
  padding: 20px 20px;
  font-size: 21px;
  line-height: 1.38;
  color: #1F2937;
  vertical-align: top;
  border-bottom: 1px solid #E5E7EB;
  background: #FFFFFF;
}
.otros-table tbody tr:last-child td { border-bottom: none; }
.otros-table a.inline-lnk {
  color: #2563EB;
  font-weight: 700;
  text-decoration: none;
}

/* ---- FOOTER ---- */
.pfoot {
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 36px;
  display: flex;
  justify-content: space-between;
  font-size: 19px;
  color: #94A3B8;
  border-top: 1px solid #E5E7EB;
  padding-top: 14px;
}
.vacio-msg {
  font-size: 25px;
  color: #64748B;
  font-style: italic;
  padding: 24px 0;
}
"""


def _e(texto: Any) -> str:
    return html_lib.escape(str(texto or ""))


def _resaltar_fechas(texto_escapado: str) -> str:
    """Resalta fechas y horarios en rojo negrita como en el modelo visual."""
    patron = re.compile(
        r"\b((?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|lun\.|mar\.|mi[eé]\.|jue\.|vie\.|s[aá]b\.|dom\.)?\s*"
        r"\d{1,2}/\d{1,2}(?:\s+a\s+las\s+\d{1,2}(?::\d{2})?\s*h?s?)?|"
        r"desde\s+hoy(?:\s*\([^)]+\))?|"
        r"\d{1,2}(?::\d{2})?\s*hs?\b)",
        re.IGNORECASE,
    )
    return patron.sub(r'<span class="hl-red">\1</span>', texto_escapado)


def _net_badge(fuente: Optional[str]) -> Tuple[str, str]:
    f = (fuente or "").lower()
    if "twitter" in f or f.startswith("x ") or f == "x" or "x.com" in f:
        return "X", "x"
    if "instagram" in f:
        return "INSTAGRAM", "ig"
    if "facebook" in f:
        return "FACEBOOK", "fb"
    return "NOTICIAS", "news"


def _url_corta(url: Optional[str]) -> str:
    if not url:
        return ""
    u = re.sub(r"^https?://(www\.)?", "", url.strip())
    return u[:68] + ("…" if len(u) > 68 else "")


def _metricas_item(it: Dict[str, Any]) -> str:
    partes = []
    likes = it.get("likes") or 0
    coms = it.get("comentarios_count") or 0
    shares = it.get("compartidos") or 0
    if likes:
        partes.append(f"{likes:,} me gusta".replace(",", "."))
    if coms:
        partes.append(f"{coms:,} comentarios".replace(",", "."))
    if shares:
        partes.append(f"{shares:,} compartidos".replace(",", "."))
    return " · ".join(partes)


def _sintesis_cluster(c: Dict[str, Any], max_chars: int = 230) -> str:
    items = c.get("hallazgos_relacionados") or []
    principal = items[0] if items else {}
    txt = texto_sin_comentarios(principal.get("resumen") or principal.get("contenido") or "")
    autor = _quien(principal)
    txt = quitar_prefijo_medio(txt, autor)
    if not txt:
        txt = c.get("titulo_cluster") or ""
    return recortar_texto_limpio(txt, max_chars)


def _clasificar_bloque(c: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """Devuelve (color_css, badge_portada, pill_detalle, grupo_kpi)."""
    t = _tipo(c)
    if t == "convocatoria":
        return ("red", "CONVOCATORIA", "CONVOCATORIA PUBLICADA", "convocatoria")
    if t in ("vigente", "reciente"):
        return ("amber", "RECLAMO", "RECLAMO SIN CONVOCATORIA CON LUGAR Y HORA", "reclamo")
    return ("blue", "SEGUIMIENTO", "ACTIVIDAD / SEGUIMIENTO", "otros")


def _portada_monitoreo(
    convocatorias: List[Dict[str, Any]],
    reclamos: List[Dict[str, Any]],
    otros: List[Dict[str, Any]],
    ventana_str: str,
    cierre_str: str,
    titulo: str,
    total_pags: int,
) -> str:
    vigentes_portada = (convocatorias + reclamos)[:4]
    tarjetas_html = ""
    for c in vigentes_portada:
        color, badge, _, _ = _clasificar_bloque(c)
        partido = c.get("partido") or "PBA"
        tit = recortar_texto_limpio(c.get("titulo_cluster") or "Hecho registrado", 86)
        if partido.lower() not in tit.lower() and partido != "Provincia de Buenos Aires":
            tit_full = f"{partido} · {tit}"
        else:
            tit_full = tit
        desc = _resaltar_fechas(_e(_sintesis_cluster(c, 195)))
        tarjetas_html += f"""
        <div class="vcard {color}">
          <div class="vcard-top">
            <div class="vcard-title">{_e(tit_full)}</div>
            <span class="vbadge {color}">{_e(badge)}</span>
          </div>
          <div class="vcard-desc">{desc}</div>
        </div>"""

    if otros:
        resumenes_otros = []
        for o in otros[:2]:
            p = o.get("partido") or "PBA"
            t = recortar_texto_limpio(o.get("titulo_cluster") or "", 65)
            resumenes_otros.append(f"{p}: {t}")
        desc_otros = _resaltar_fechas(_e("; ".join(resumenes_otros) + "."))
        tarjetas_html += f"""
        <div class="vcard blue">
          <div class="vcard-top">
            <div class="vcard-title">Otros · {len(otros)} {'actividad' if len(otros) == 1 else 'actividades'}</div>
            <span class="vbadge blue">SEGUIMIENTO</span>
          </div>
          <div class="vcard-desc">{desc_otros}</div>
        </div>"""

    if not tarjetas_html:
        tarjetas_html = '<div class="vacio-msg">Sin convocatorias ni reclamos relevantes registrados en esta ventana.</div>'

    return f"""
<section class="page">
  <header class="hero">
    <div class="hero-kicker">Provincia de Buenos Aires</div>
    <h1>{_e(titulo)}</h1>
    <div class="hero-pills">
      <div class="hero-pill"><span class="pdot red"></span>Ventana: <strong>{_e(ventana_str)}</strong></div>
      <div class="hero-pill"><span class="pdot blue"></span>Cierre: <strong>{_e(cierre_str)}</strong></div>
    </div>
  </header>
  <div class="wrap">
    <div class="kpi-grid">
      <div class="kpi-card red">
        <div class="kpi-num">{len(convocatorias)}</div>
        <div class="kpi-lbl">Convocatorias vigentes<br>con lugar y hora</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-num">{len(reclamos)}</div>
        <div class="kpi-lbl">Reclamos relevantes<br>sin convocatoria</div>
      </div>
      <div class="kpi-card blue">
        <div class="kpi-num">{len(otros)}</div>
        <div class="kpi-lbl">Otras actividades<br>registradas</div>
      </div>
    </div>
    <div class="sec-title">Vigentes</div>
    {tarjetas_html}
  </div>
  <div class="pfoot"><span>Termómetro Digital · Provincia de Buenos Aires</span><span>1 / {total_pags}</span></div>
</section>"""


def _pagina_detalle_monitoreo(
    c: Dict[str, Any],
    pag: int,
    total_pags: int,
    ahora: datetime,
) -> str:
    color, _, pill_txt, grupo = _clasificar_bloque(c)
    dot_cls = "red" if color == "red" else ("amber" if color == "amber" else "blue")
    partido = c.get("partido") or "Provincia de Buenos Aires"
    tit = recortar_texto_limpio(c.get("titulo_cluster") or "Hecho registrado", 82)
    if partido.lower() not in tit.lower() and partido != "Provincia de Buenos Aires":
        tit_full = f"{partido} · {tit}"
    else:
        tit_full = tit

    items = c.get("hallazgos_relacionados") or []
    principal = items[0] if items else {}
    que_paso = _resaltar_fechas(_e(_sintesis_cluster(c, 270)))
    donde = partido
    quienes_list = []
    for it in items[:4]:
        q = _quien(it)
        if q and q not in quienes_list:
            quienes_list.append(q)
    quienes = ", ".join(quienes_list[:3]) if quienes_list else "Difusión en redes y medios locales"
    fuente_txt = f"{_quien(principal)} ({_red(principal.get('fuente'))}), {_fecha_corta(principal, ahora)}"
    met_p = _metricas_item(principal)
    if met_p:
        fuente_txt += f" · {met_p}"
    conv_txt = "Convocatoria detectada en la publicación." if grupo == "convocatoria" else "ninguna publicada."

    # Imágenes / tarjeta visual principal
    imgs = _imagenes(c)[:2]
    media_html = ""
    if len(imgs) >= 2:
        cards = ""
        for it_img, src in imgs:
            url_i = it_img.get("url") or ""
            btn = (
                f'<a class="btn-link" href="{_e(url_i)}" target="_blank">Link de la publicación ↗</a>'
                if es_url_publicacion_valida(url_i)
                else ""
            )
            met = _metricas_item(it_img)
            cap = f"{_e(_quien(it_img))} · {_e(_fecha_corta(it_img, ahora))}"
            if met:
                cap += f"<br>{_e(met)}"
            cards += f"""
            <div class="mcard">
              <img src="{_e(src)}" alt="">
              {btn}
              <div class="mcard-cap">{cap}</div>
            </div>"""
        media_html = f'<div class="media-grid">{cards}</div>'
    elif len(imgs) == 1:
        it_img, src = imgs[0]
        url_i = it_img.get("url") or ""
        btn = (
            f'<a class="btn-link" href="{_e(url_i)}" target="_blank">Link de la publicación ↗</a>'
            if es_url_publicacion_valida(url_i)
            else ""
        )
        met = _metricas_item(it_img)
        cap = f"{_e(_quien(it_img))} · {_e(_red(it_img.get('fuente')))} · {_e(_fecha_corta(it_img, ahora))}"
        if met:
            cap += f" · {_e(met)}"
        media_html = f"""
        <div class="media-single">
          <div class="mcard">
            <img src="{_e(src)}" alt="">
            {btn}
            <div class="mcard-cap">{cap}</div>
          </div>
        </div>"""
    else:
        url_p = principal.get("url") or ""
        if es_url_publicacion_valida(url_p):
            media_html = f"""
            <div class="media-single">
              <div class="mcard" style="padding: 26px;">
                <a class="btn-link" href="{_e(url_p)}" target="_blank">Link de la publicación ↗</a>
                <div class="mcard-cap">{_e(fuente_txt)}</div>
              </div>
            </div>"""

    # Otras publicaciones del mismo cluster
    urls_vistas = {it_img.get("url") for it_img, _ in imgs}
    if not imgs and principal.get("url"):
        urls_vistas.add(principal.get("url"))

    otras_rows = ""
    count_otras = 0
    for it in items:
        if count_otras >= 6:
            break
        u = (it.get("url") or "").strip()
        if u and u in urls_vistas:
            continue
        if u:
            urls_vistas.add(u)
        tag_lbl, tag_cls = _net_badge(it.get("fuente"))
        autor_i = _quien(it)
        fecha_i = _fecha_corta(it, ahora)
        met_i = _metricas_item(it)
        lnk_i = (
            f' · <a href="{_e(u)}" target="_blank">{_e(_url_corta(u))}</a>'
            if es_url_publicacion_valida(u)
            else ""
        )
        met_part = f" · {_e(met_i)}" if met_i else ""
        otras_rows += f"""
        <div class="pub-row">
          <span class="net-tag {tag_cls}">{tag_lbl}</span>
          <div><strong>{_e(autor_i)}</strong> · {_e(fecha_i)}{met_part}{lnk_i}</div>
        </div>"""
        count_otras += 1

    otras_html = ""
    if otras_rows:
        otras_html = f"""
        <div class="sub-h2">Otras publicaciones</div>
        <div class="pub-list">{otras_rows}</div>"""

    return f"""
<section class="page">
  <div class="wrap-detail">
    <div class="top-pill {color}"><span class="pdot {dot_cls}"></span>{_e(pill_txt)}</div>
    <h1 class="detail-h1">{_e(tit_full)}</h1>
    <div class="detail-box {color}">
      <p><strong>Qué pasó:</strong> {que_paso}</p>
      <p><strong>Dónde:</strong> {_e(donde)}</p>
      <p><strong>Quiénes:</strong> {_e(quienes)}</p>
      <p><strong>Fuente:</strong> {_e(fuente_txt)}</p>
      <p><strong>Convocatoria:</strong> {_e(conv_txt)}</p>
    </div>
    {media_html}
    {otras_html}
  </div>
  <div class="pfoot"><span>Termómetro Digital · Provincia de Buenos Aires</span><span>{pag} / {total_pags}</span></div>
</section>"""


def _pagina_otros_tabla(
    otros: List[Dict[str, Any]],
    pag: int,
    total_pags: int,
    ahora: datetime,
) -> str:
    proximas = [c for c in otros if c.get("es_convocatoria")]
    realizadas = [c for c in otros if not c.get("es_convocatoria")]

    def _filas(lista: List[Dict[str, Any]]) -> str:
        out = ""
        for c in lista[:8]:
            items = c.get("hallazgos_relacionados") or []
            p0 = items[0] if items else {}
            partido = c.get("partido") or "PBA"
            org = recortar_texto_limpio(_quien(p0), 34)
            act = recortar_texto_limpio(c.get("titulo_cluster") or "", 115)
            u = p0.get("url") or ""
            lnk = f' <a class="inline-lnk" href="{_e(u)}" target="_blank">Link ↗</a>' if es_url_publicacion_valida(u) else ""
            fecha = _fecha_corta(p0, ahora) or "Sin fecha"
            out += f"""
            <tr>
              <td><strong>{_e(partido)}</strong></td>
              <td>{_e(org)}</td>
              <td>{_e(act)}{lnk}</td>
              <td><span class="hl-red">{_e(fecha)}</span></td>
              <td>{_e(partido)}</td>
            </tr>"""
        return out

    cuerpo = ""
    if proximas:
        cuerpo += '<tr class="grp-row"><td colspan="5">PRÓXIMAS / EN CURSO</td></tr>' + _filas(proximas)
    if realizadas:
        cuerpo += '<tr class="grp-row"><td colspan="5">REALIZADAS / SEGUIMIENTO</td></tr>' + _filas(realizadas)

    return f"""
<section class="page">
  <div class="wrap-detail">
    <div class="sec-title">Otros</div>
    <table class="otros-table">
      <thead>
        <tr>
          <th style="width:17%;">Partido</th>
          <th style="width:20%;">Organización / Fuente</th>
          <th style="width:35%;">Actividad</th>
          <th style="width:15%;">Fecha / hora</th>
          <th style="width:13%;">Lugar</th>
        </tr>
      </thead>
      <tbody>
        {cuerpo}
      </tbody>
    </table>
  </div>
  <div class="pfoot"><span>Termómetro Digital · Provincia de Buenos Aires</span><span>{pag} / {total_pags}</span></div>
</section>"""


def renderizar_monitoreo(
    clusters: List[Dict[str, Any]],
    ventana_str: str,
    titulo: Optional[str] = None,
    ahora: Optional[datetime] = None,
) -> str:
    ahora = ahora or datetime.now()
    titulo = titulo or "Monitoreo · Termómetro Digital PBA"
    cierre_str = ahora.strftime("%d/%m/%Y %H:%M")

    orden = {id(c): i for i, c in enumerate(clusters)}
    clusters = sorted(clusters, key=lambda c: (_ORDEN_TIPOS.index(_tipo(c)), -_peso_fuentes(c), orden[id(c)]))

    convocatorias, reclamos, otros = [], [], []
    for c in clusters:
        _, _, _, grp = _clasificar_bloque(c)
        if grp == "convocatoria":
            convocatorias.append(c)
        elif grp == "reclamo":
            reclamos.append(c)
        else:
            otros.append(c)

    principales = (convocatorias + reclamos)[:MAX_DETALLES]
    if not principales and otros:
        principales = otros[:3]
        otros = otros[3:]

    tiene_otros_tabla = len(otros) > 0
    total_pags = 1 + len(principales) + (1 if tiene_otros_tabla else 0)

    secciones = [
        _portada_monitoreo(convocatorias, reclamos, otros, ventana_str, cierre_str, titulo, total_pags)
    ]
    pag = 2
    for c in principales:
        secciones.append(_pagina_detalle_monitoreo(c, pag, total_pags, ahora))
        pag += 1
    if tiene_otros_tabla:
        secciones.append(_pagina_otros_tabla(otros, pag, total_pags, ahora))

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{_e(titulo)}</title>
<style>{CSS_MONITOREO}</style>
</head>
<body>
{''.join(secciones)}
</body>
</html>
"""


def generar_html_monitoreo(
    edicion_id: Optional[int] = None,
    horas_atras: Optional[int] = None,
    titulo_custom: Optional[str] = None,
) -> str:
    """Genera el HTML del reporte en formato Monitoreo Tarjetas 9:16."""
    conn = get_conn()
    ahora_dt = datetime.now()
    if horas_atras:
        inicio_dt = ahora_dt - timedelta(hours=horas_atras)
        corte_iso = inicio_dt.isoformat(timespec="seconds")
        filas = conn.execute(
            "SELECT * FROM hallazgos WHERE fecha_deteccion >= ? OR ultima_deteccion >= ? ORDER BY es_convocatoria DESC, id DESC",
            (corte_iso, corte_iso),
        ).fetchall()
        ventana_str = f"{inicio_dt.strftime('%d/%m %H:%M')} a {ahora_dt.strftime('%d/%m %H:%M')}"
    else:
        if edicion_id is None:
            row_max = conn.execute("SELECT MAX(id) AS m FROM ediciones").fetchone()
            edicion_id = row_max["m"] if row_max and row_max["m"] else 1
        filas = conn.execute(
            "SELECT * FROM hallazgos WHERE edicion_id = ? OR ultima_edicion_id = ? ORDER BY es_convocatoria DESC, id DESC",
            (edicion_id, edicion_id),
        ).fetchall()
        inicio_dt = ahora_dt - timedelta(hours=24)
        ventana_str = f"{inicio_dt.strftime('%d/%m %H:%M')} a {ahora_dt.strftime('%d/%m %H:%M')}"
    conn.close()

    vigentes, _ = clasificar_descartes_y_vigentes([dict(f) for f in filas])
    clusters = agrupar_con_contexto(vigentes, edicion_id if not horas_atras else None)
    return renderizar_monitoreo(
        clusters,
        ventana_str=ventana_str,
        titulo=titulo_custom,
        ahora=ahora_dt,
    )
