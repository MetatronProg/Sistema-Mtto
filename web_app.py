import os
import io
import base64
import asyncio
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
# Leídas exclusivamente desde Render Environment
# ==========================================
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
AUTH_URL = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
REST_URL = f"{SUPABASE_URL}/rest/v1"
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

BG_DARK = "#090D16"
CARD_BG = "#111827"
NEON_CYAN = "#00F0FF"
NEON_AMBER = "#FFB800"
NEON_GREEN = "#00E676"
NEON_RED = "#FF3D71"
NEON_PURPLE = "#B388FF"
BORDER_GLOW = "#1E293B"


def autenticar_supervisor(email: str, password: str) -> dict:
    """Autentica contra Supabase Auth y devuelve el token JWT de sesión."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("Variables SUPABASE_URL o SUPABASE_KEY no configuradas en Render.")
    res = httpx.post(
        AUTH_URL,
        headers={"apikey": SUPABASE_KEY, "Content-Type": "application/json"},
        json={"email": email.strip(), "password": password},
        timeout=15,
        verify=certifi.where(),
    )
    if res.status_code != 200:
        err = res.json().get("error_description") or res.json().get("msg") or "Credenciales inválidas"
        raise PermissionError(err)
    return res.json()


def generar_excel_en_memoria(access_token: str) -> bytes:
    """Descarga los datos con el token JWT del supervisor y construye el Excel de 5 hojas."""
    headers_auth = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    def get_df(endpoint: str) -> pd.DataFrame:
        res = httpx.get(f"{REST_URL}/{endpoint}", headers=headers_auth, timeout=15, verify=certifi.where())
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

    sesion = {"token": "", "email": "", "intentos": 0}
    url_launcher = ft.UrlLauncher()

    def toast(texto: str, color: str = NEON_GREEN):
        sb = ft.SnackBar(
            content=ft.Text(texto, color=BG_DARK, weight=ft.FontWeight.BOLD),
            bgcolor=color,
            open=True,
        )
        page.overlay.append(sb)
        page.update()

    async def abrir_enlace(url: str):
        if url:
            await url_launcher.launch_url(url)

    async def descargar_excel_navegador(e):
        if not sesion["token"]:
            toast("Sesión expirada. Vuelve a iniciar sesión.", NEON_RED)
            return
        toast("Generando Bitácora Excel de 5 hojas...", NEON_CYAN)
        try:
            excel_bytes = await asyncio.to_thread(generar_excel_en_memoria, sesion["token"])
            b64 = base64.b64encode(excel_bytes).decode("utf-8")
            nombre = f"Bitacora_Mtto_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            data_url = f"data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64}"
            await url_launcher.launch_url(data_url)
            toast(f"Excel listo ({nombre}). Revisa tus Descargas.", NEON_GREEN)
        except Exception as ex:
            toast(f"Error al exportar: {ex}", NEON_RED)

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
        if not sesion["token"]:
            return
        tabla_bitacora.rows.clear()
        headers_auth = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {sesion['token']}",
        }
        try:
            res = httpx.get(f"{REST_URL}/tiempos_muertos?select=*&order=id.desc&limit=30", headers=headers_auth, timeout=12, verify=certifi.where())
            if res.status_code == 200:
                for f in res.json():
                    foto = f.get("foto_evidencia_url") or ""
                    btn_foto = (
                        ft.TextButton("Ver Foto", on_click=lambda ev, u=foto: page.run_task(abrir_enlace, u))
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
            else:
                toast("Token inválido o sin permisos RLS en Supabase.", NEON_RED)
        except Exception as ex:
            toast(f"Error al cargar datos: {ex}", NEON_RED)
        page.update()

    def cerrar_sesion_web(e):
        sesion["token"] = ""
        sesion["email"] = ""
        tabla_bitacora.rows.clear()
        contenedor_web.visible = False
        login_box.visible = True
        toast("Sesión cerrada de forma segura.", NEON_AMBER)

    lbl_operador = ft.Text("Sincronizado con Supabase Auth", size=12, color=NEON_CYAN)

    header_web = ft.Container(
        padding=18,
        bgcolor=CARD_BG,
        border_radius=12,
        border=ft.Border.all(1, NEON_CYAN),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            controls=[
                ft.Row([
                    ft.Icon(ft.Icons.PRECISION_MANUFACTURING, color=NEON_CYAN, size=32),
                    ft.Column([
                        ft.Text("MTTO BIELAS OS // CONSOLA DE ESCRITORIO", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                        lbl_operador,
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
                        on_click=lambda e: page.run_task(descargar_excel_navegador, e),
                    ),
                    ft.IconButton(icon=ft.Icons.LOGOUT, icon_color=NEON_RED, tooltip="Cerrar sesión", on_click=cerrar_sesion_web),
                ], spacing=10),
            ],
        ),
    )

    in_email_web = ft.TextField(label="Correo de Supervisor", border_color=NEON_CYAN, width=290)
    in_pass_web = ft.TextField(label="Contraseña", password=True, can_reveal_password=True, border_color=NEON_CYAN, width=290)
    spinner_login = ft.ProgressRing(width=20, height=20, visible=False)
    contenedor_web = ft.Column(visible=False, spacing=16, controls=[header_web, ft.Row([tabla_bitacora], scroll=ft.ScrollMode.ADAPTIVE)])

    async def desbloquear_web(e):
        if sesion["intentos"] >= 5:
            toast("Demasiados intentos fallidos. Espera 30 segundos.", NEON_RED)
            await asyncio.sleep(30)
            sesion["intentos"] = 0
            return

        if not in_email_web.value.strip() or not in_pass_web.value:
            toast("Ingresa correo y contraseña.", NEON_RED)
            return

        spinner_login.visible = True
        page.update()
        try:
            data = await asyncio.to_thread(autenticar_supervisor, in_email_web.value, in_pass_web.value)
            sesion["token"] = data["access_token"]
            sesion["email"] = data.get("user", {}).get("email", in_email_web.value.strip())
            sesion["intentos"] = 0
            in_pass_web.value = ""
            lbl_operador.value = f"Supervisor autenticado: {sesion['email']}"
            login_box.visible = False
            contenedor_web.visible = True
            refrescar_tabla_web()
        except Exception as ex:
            sesion["intentos"] += 1
            toast(f"Acceso denegado: {ex}", NEON_RED)
        finally:
            spinner_login.visible = False
            page.update()

    in_pass_web.on_submit = lambda e: page.run_task(desbloquear_web, e)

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
                    in_email_web,
                    in_pass_web,
                    ft.Row([
                        ft.Button("Entrar al Panel", bgcolor=NEON_CYAN, color=BG_DARK, width=240, height=44, on_click=lambda e: page.run_task(desbloquear_web, e)),
                        spinner_login,
                    ], alignment=ft.MainAxisAlignment.CENTER),
                ],
            ),
        ),
    )

    page.add(login_box, contenedor_web)


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 8550))
    ft.run(main, view=ft.AppView.WEB_BROWSER, host="0.0.0.0", port=puerto)
