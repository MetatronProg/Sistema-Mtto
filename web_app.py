import os
import io
import time
import base64
import tempfile
import flet as ft
import httpx
import certifi
import pandas as pd
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill
from collections import Counter
from datetime import datetime, timedelta

# ==========================================
# CREDENCIALES DE SUPABASE (MTTO BIELAS OS)
# ==========================================
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
REST_URL = f"{SUPABASE_URL}/rest/v1"
STORAGE_URL = f"{SUPABASE_URL}/storage/v1/object/evidencias"
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
NIP_SUPERVISOR = os.environ.get("NIP_SUPERVISOR", "")

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

TURNOS_MINUTOS = {
    "1ro Diurno (8.0h)": 480.0,
    "2do Vespertino (7.5h)": 450.0,
    "3ro Nocturno (8.5h)": 510.0,
}

BG_DARK = "#090D16"
CARD_BG = "#111827"
NEON_CYAN = "#00F0FF"
NEON_AMBER = "#FFB800"
NEON_GREEN = "#00E676"
NEON_RED = "#FF3D71"
NEON_PURPLE = "#B388FF"
BORDER_GLOW = "#1E293B"

def generar_excel_en_memoria() -> bytes:
    """Descarga los datos de Supabase y construye el Excel de 5 hojas en memoria."""
    def get_df(endpoint: str) -> pd.DataFrame:
        res = httpx.get(f"{REST_URL}/{endpoint}", headers=HEADERS, timeout=15, verify=certifi.where())
        return pd.DataFrame(res.json()) if res.status_code == 200 else pd.DataFrame()

    # 1. Refacciones
    df_ref = get_df("refacciones?select=*&order=nombre.asc")
    cols_ref = ["codigo", "nombre", "categoria", "palabras_clave", "ubicacion", "stock", "foto_url"]
    df_ref = df_ref[[c for c in cols_ref if c in df_ref.columns]] if not df_ref.empty else pd.DataFrame(columns=cols_ref)

    # 2. Tiempos Muertos
    df_tm = get_df("tiempos_muertos?select=*&order=id.desc")
    cols_tm = ["fecha", "turno", "linea_maquina", "tipo_falla", "descripcion_falla", "hora_inicio", "hora_entrega", "tiempo_muerto_min", "refaccion_usada", "cantidad_usada", "acciones_tomadas", "tecnico", "foto_evidencia_url"]
    if not df_tm.empty:
        if "turno" not in df_tm.columns:
            df_tm["turno"] = "1ro Diurno (8.0h)"
        ini = pd.to_datetime(df_tm["hora_inicio"], format="%H:%M", errors="coerce")
        ent = pd.to_datetime(df_tm["hora_entrega"], format="%H:%M", errors="coerce")
        df_tm["tiempo_muerto_min"] = ((ent - ini).dt.total_seconds() / 60).fillna(0)
        df_tm = df_tm[[c for c in cols_tm if c in df_tm.columns]]
    else:
        df_tm = pd.DataFrame(columns=cols_tm)

    # 3. KPIs 14 días
    fecha_14d = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
    df_14d = df_tm[df_tm["fecha"] >= fecha_14d] if not df_tm.empty else df_tm
    tiempo_plan = 480.0 * 12
    total_tm = df_14d["tiempo_muerto_min"].sum() if not df_14d.empty else 0.0
    n_fallas = len(df_14d)
    disp = max(0.0, ((tiempo_plan - total_tm) / tiempo_plan) * 100.0)
    oee = disp * 0.90
    mttr = (total_tm / n_fallas) if n_fallas > 0 else 0.0
    mtbf = ((tiempo_plan - total_tm) / n_fallas) if n_fallas > 0 else tiempo_plan

    if not df_14d.empty:
        eventos = (df_14d["linea_maquina"] + " - " + df_14d["descripcion_falla"]).tolist()
        falla_rep, c_rep = Counter(eventos).most_common(1)[0]
    else:
        falla_rep, c_rep = "Sin fallas en 14d", 0

    df_kpis = pd.DataFrame({
        "Indicador (14 Días)": ["Disponibilidad (%)", "OEE Global (%)", "MTTR (Min)", "Tiempo Muerto (Min)", "MTBF (Min)"],
        "Valor": [round(disp, 1), round(oee, 1), round(mttr, 1), round(total_tm, 1), round(mtbf, 1)],
        "Detalle": [
            f"Base {int(tiempo_plan)} min planificados",
            "Factor fijo 90% Rendimiento/Calidad",
            "Tiempo medio de reparación",
            f"Falla más repetitiva: {falla_rep} ({c_rep}x)",
            f"Total de paros en quincena: {n_fallas}",
        ],
    })

    # 4. Faltantes y Obsoletas
    df_falt = get_df("solicitudes_refacciones?select=*&order=id.desc")
    cols_falt = ["fecha", "estatus", "especialidad", "motivo", "tipo_refaccion", "numero_parte", "numero_modelo", "descripcion", "linea_maquina", "tecnico", "foto_url"]
    df_falt = df_falt[[c for c in cols_falt if c in df_falt.columns]] if not df_falt.empty else pd.DataFrame(columns=cols_falt)

    # 5. Vacaciones
    df_vac = get_df("vacaciones?select=*&order=id.desc")
    cols_vac = ["tecnico_nombre", "nomina", "turno", "telefono", "estatus", "total_dias", "dias_en_contra", "dias_solicitados", "tecnico_cubre", "nota_admin"]
    if not df_vac.empty:
        if "dias_solicitados" in df_vac.columns:
            df_vac["dias_solicitados"] = df_vac["dias_solicitados"].apply(lambda x: ", ".join(x) if isinstance(x, list) else str(x))
        df_vac = df_vac[[c for c in cols_vac if c in df_vac.columns]]
    else:
        df_vac = pd.DataFrame(columns=cols_vac)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_ref.to_excel(writer, sheet_name="1_Refacciones", index=False)
        df_tm.to_excel(writer, sheet_name="2_Tiempos_Muertos", index=False)
        df_kpis.to_excel(writer, sheet_name="3_KPIs_y_OEE_14D", index=False)
        df_falt.to_excel(writer, sheet_name="4_Faltantes_Obsoletas", index=False)
        df_vac.to_excel(writer, sheet_name="5_Vacaciones_Coberturas", index=False)

    buffer.seek(0)
    wb = openpyxl.load_workbook(buffer)
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for sheet in wb.worksheets:
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = header_font
        for col in sheet.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max_len + 5, 60)

    ws_kpi = wb["3_KPIs_y_OEE_14D"]
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "KPIs Quincenales (14 Días)"
    data = Reference(ws_kpi, min_col=2, min_row=1, max_row=6)
    cats = Reference(ws_kpi, min_col=1, min_row=2, max_row=6)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    ws_kpi.add_chart(chart, "A9")

    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()
async def main(page: ft.Page):
    page.title = "MTTO BIELAS OS // CONSOLA WEB SUPERVISOR"
    page.bgcolor = BG_DARK
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 16
    page.scroll = ft.ScrollMode.ADAPTIVE

    def toast(texto: str, color: str = NEON_GREEN):
        sb = ft.SnackBar(
            content=ft.Text(texto, color=BG_DARK, weight=ft.FontWeight.BOLD),
            bgcolor=color,
            open=True,
        )
        page.overlay.append(sb)
        page.update()

    def descargar_excel_navegador(e):
        toast("Generando Bitácora Excel de 5 hojas...", NEON_CYAN)
        try:
            excel_bytes = generar_excel_en_memoria()
            b64 = base64.b64encode(excel_bytes).decode("utf-8")
            nombre = f"Bitacora_Mtto_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            # Descarga directa en el navegador mediante Data URI
            data_url = f"data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64}"
            page.launch_url(data_url)
            toast(f"Excel listo ({nombre}). Revisa tus Descargas.", NEON_GREEN)
        except Exception as ex:
            toast(f"Error al exportar: {ex}", NEON_RED)

    # Tabla en vivo de últimos reportes para consulta rápida en oficina
    tabla_bitacora = ft.DataTable(
        border=ft.Border.all(1, BORDER_GLOW),
        heading_row_color="#1E293B",
        columns=[
            ft.DataColumn(ft.Text("Fecha", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Turno", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Línea / Máquina", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Falla", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Horario", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Técnico", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Evidencia", color=NEON_CYAN, weight=ft.FontWeight.BOLD)),
        ],
        rows=[],
    )

    def refrescar_tabla_web(e=None):
        tabla_bitacora.rows.clear()
        try:
            res = httpx.get(f"{REST_URL}/tiempos_muertos?select=*&order=id.desc&limit=30", headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code == 200:
                for f in res.json():
                    foto = f.get("foto_evidencia_url") or ""
                    btn_foto = (
                        ft.TextButton("Ver Foto", on_click=lambda ev, u=foto: page.launch_url(u))
                        if foto
                        else ft.Text("-", color=ft.Colors.GREY_500)
                    )
                    tabla_bitacora.rows.append(
                        ft.DataRow(
                            cells=[
                                ft.DataCell(ft.Text(str(f.get("fecha", "")), size=12)),
                                ft.DataCell(ft.Text(str(f.get("turno", "")), size=12)),
                                ft.DataCell(ft.Text(str(f.get("linea_maquina", "")), size=12, weight=ft.FontWeight.BOLD)),
                                ft.DataCell(ft.Text(str(f.get("descripcion_falla", "")), size=12)),
                                ft.DataCell(ft.Text(f"{f.get('hora_inicio','')} - {f.get('hora_entrega','')}", size=12)),
                                ft.DataCell(ft.Text(str(f.get("tecnico", "")), size=12)),
                                ft.DataCell(btn_foto),
                            ]
                        )
                    )
        except Exception as ex:
            toast(f"Error al cargar datos: {ex}", NEON_RED)
        page.update()

    # Encabezado Web Supervisor
    header_web = ft.Container(
        padding=18,
        bgcolor=CARD_BG,
        border_radius=12,
        border=ft.Border.all(1, NEON_CYAN),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row([
                    ft.Icon(ft.Icons.PRECISION_MANUFACTURING, color=NEON_CYAN, size=32),
                    ft.Column([
                        ft.Text("MTTO BIELAS OS // CONSOLA DE ESCRITORIO", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                        ft.Text("Sincronizado en tiempo real con Supabase", size=12, color=NEON_CYAN),
                    ], spacing=2),
                ]),
                ft.Row([
                    ft.Button("Actualizar Datos", icon=ft.Icons.REFRESH, on_click=refrescar_tabla_web),
                    ft.Button(
                        "DESCARGAR BITÁCORA EXCEL (5 HOJAS)",
                        icon=ft.Icons.DOWNLOAD,
                        bgcolor=NEON_GREEN,
                        color=BG_DARK,
                        height=44,
                        on_click=descargar_excel_navegador,
                    ),
                ], spacing=10),
            ],
        ),
    )

    # Pantalla de bloqueo por NIP para oficina
    in_nip_web = ft.TextField(label="Ingresa tu NIP de Supervisor", password=True, can_reveal_password=True, width=280, on_submit=lambda e: desbloquear_web(None))
    contenedor_web = ft.Column(visible=False, spacing=16, controls=[header_web, ft.Row([tabla_bitacora], scroll=ft.ScrollMode.ADAPTIVE)])

    def desbloquear_web(e):
        if in_nip_web.value == NIP_SUPERVISOR:
            login_box.visible = False
            contenedor_web.visible = True
            refrescar_tabla_web()
        else:
            toast("NIP INCORRECTO", NEON_RED)

    login_box = ft.Container(
        alignment=ft.Alignment.CENTER,
        padding=40,
        content=ft.Container(
            padding=24,
            bgcolor=CARD_BG,
            border_radius=14,
            border=ft.Border.all(1, NEON_CYAN),
            width=360,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=14,
                controls=[
                    ft.Icon(ft.Icons.LOCK_PERSON, color=NEON_CYAN, size=42),
                    ft.Text("ACCESO CONSOLA SUPERVISOR", size=16, weight=ft.FontWeight.BOLD, color=NEON_CYAN),
                    in_nip_web,
                    ft.Button("Entrar al Panel", bgcolor=NEON_CYAN, color=BG_DARK, width=280, height=44, on_click=desbloquear_web),
                ],
            ),
        ),
    )

    page.add(login_box, contenedor_web)

# En servidor web (Render), Flet escucha en el puerto asignado por la variable PORT
puerto = int(os.environ.get("PORT", 8550))
ft.run(main, view=ft.AppView.WEB_BROWSER, host="0.0.0.0", port=puerto)
