##Parte 1
import os
import json
import time
import asyncio
import tempfile
import flet as ft
import httpx
import certifi
from collections import Counter
from datetime import datetime, timedelta

try:
    import flet_camera as fc
    CAMARA_SOPORTADA = True
except ImportError:
    fc = None
    CAMARA_SOPORTADA = False

try:
    from secrets_app import SUPABASE_URL, SUPABASE_KEY
except ImportError:
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

SUPABASE_URL = SUPABASE_URL.rstrip("/")
AUTH_URL = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
REST_URL = f"{SUPABASE_URL}/rest/v1"
STORAGE_URL = f"{SUPABASE_URL}/storage/v1/object/evidencias"

SESION_ADMIN = {"token": "", "email": ""}

def get_headers(prefer: str = "return=representation") -> dict:
    token = SESION_ADMIN["token"] or SUPABASE_KEY
    h = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    if prefer:
        h["Prefer"] = prefer
    return h

def login_supervisor_supabase(email: str, password: str) -> str:
    res = httpx.post(
        AUTH_URL,
        headers={"apikey": SUPABASE_KEY, "Content-Type": "application/json"},
        json={"email": email.strip(), "password": password},
        timeout=15,
        verify=certifi.where(),
    )
    if res.status_code != 200:
        raise PermissionError("Correo o contraseña de supervisor incorrectos.")
    data = res.json()
    SESION_ADMIN["token"] = data["access_token"]
    SESION_ADMIN["email"] = data.get("user", {}).get("email", email.strip())
    return SESION_ADMIN["token"]
## Parte 2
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

def subir_foto_supabase(ruta_local: str, prefijo: str) -> str:
    if not ruta_local or not os.path.exists(ruta_local):
        return ""
    ext = os.path.splitext(ruta_local)[1].lower() or ".jpg"
    nombre_archivo = f"{prefijo}_{int(time.time())}{ext}"
    mime = "image/png" if ext == ".png" else "image/jpeg"
    token = SESION_ADMIN["token"] or SUPABASE_KEY
    headers_up = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {token}",
        "Content-Type": mime,
        "x-upsert": "true",
    }
    with open(ruta_local, "rb") as f:
        contenido = f.read()
    res = httpx.post(
        f"{STORAGE_URL}/{nombre_archivo}",
        content=contenido,
        headers=headers_up,
        timeout=25,
        verify=certifi.where(),
    )
    if res.status_code in (200, 201):
        return f"{SUPABASE_URL}/storage/v1/object/public/evidencias/{nombre_archivo}"
    raise Exception(f"Storage ({res.status_code}): {res.text}")

def mostrar_toast(page: ft.Page, texto: str, color: str = NEON_GREEN):
    sb = ft.SnackBar(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.BOLT, color=BG_DARK),
                ft.Text(texto, color=BG_DARK, weight=ft.FontWeight.BOLD, expand=True),
            ]
        ),
        bgcolor=color,
        behavior=ft.SnackBarBehavior.FLOATING,
        open=True,
    )
    page.overlay.append(sb)
    page.update()
## Parte 3
def pedir_login_supervisor(page: ft.Page, al_autenticar_cb):
    if SESION_ADMIN["token"]:
        al_autenticar_cb()
        return

    in_email = ft.TextField(label="Correo Supervisor", border_color=NEON_CYAN)
    in_pass = ft.TextField(label="Contraseña", password=True, can_reveal_password=True, border_color=NEON_CYAN)

    def cerrar_login(ev):
        dlg_auth.open = False
        page.update()

    def validar_login(ev):
        if not in_email.value or not in_pass.value:
            mostrar_toast(page, "Ingresa correo y contraseña", NEON_AMBER)
            return
        try:
            login_supervisor_supabase(in_email.value, in_pass.value)
            cerrar_login(None)
            mostrar_toast(page, f"Modo Supervisor activo: {SESION_ADMIN['email']}", NEON_GREEN)
            al_autenticar_cb()
        except Exception as ex:
            mostrar_toast(page, str(ex), NEON_RED)

    dlg_auth = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Row([ft.Icon(ft.Icons.ADMIN_PANEL_SETTINGS, color=NEON_CYAN), ft.Text("ACCESO SUPERVISOR", color=NEON_CYAN, weight=ft.FontWeight.BOLD, size=15)]),
        content=ft.Column([in_email, in_pass], tight=True, spacing=10),
        actions=[
            ft.TextButton("Cancelar", on_click=cerrar_login),
            ft.Button("Entrar", bgcolor=NEON_CYAN, color=BG_DARK, on_click=validar_login),
        ],
    )
    page.overlay.append(dlg_auth)
    dlg_auth.open = True
    page.update()

async def ejecutar_camara_directa(page: ft.Page, destino: str, aplicar_cb):
    if not CAMARA_SOPORTADA:
        mostrar_toast(page, "Cámara no disponible en este equipo; usa Galería", NEON_AMBER)
        return
    try:
        visor_camara = fc.Camera(expand=True, preview_enabled=True)

        def cerrar_dialogo(e):
            dlg_cam.open = False
            page.update()

        async def tomar_foto_click(e):
            try:
                img_bytes = await visor_camara.take_picture()
                if img_bytes:
                    ruta_temp = os.path.join(tempfile.gettempdir(), f"captura_{destino}_{int(time.time())}.jpg")
                    with open(ruta_temp, "wb") as f_img:
                        f_img.write(img_bytes)
                    aplicar_cb(destino, ruta_temp, "Foto de Cámara")
                    mostrar_toast(page, "Foto capturada", NEON_GREEN)
                cerrar_dialogo(None)
            except Exception as ex_cap:
                mostrar_toast(page, f"Error al capturar: {ex_cap}", NEON_RED)

        dlg_cam = ft.AlertDialog(
            modal=True,
            bgcolor=CARD_BG,
            title=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("CÁMARA DE EVIDENCIA", size=15, weight=ft.FontWeight.BOLD, color=NEON_CYAN),
                    ft.IconButton(icon=ft.Icons.CLOSE, icon_color=NEON_RED, on_click=cerrar_dialogo),
                ],
            ),
            content=ft.Container(width=320, height=380, border_radius=12, clip_behavior=ft.ClipBehavior.HARD_EDGE, content=visor_camara),
            actions=[ft.Button("CAPTURAR FOTO", icon=ft.Icons.CAMERA, bgcolor=NEON_CYAN, color=BG_DARK, on_click=tomar_foto_click, width=300, height=45)],
            actions_alignment=ft.MainAxisAlignment.CENTER,
        )
        page.overlay.append(dlg_cam)
        dlg_cam.open = True
        page.update()

        camaras = await visor_camara.get_available_cameras()
        if not camaras:
            cerrar_dialogo(None)
            mostrar_toast(page, "En PC usa Galería; en celular abre Cámara", NEON_AMBER)
            return

        cam_trasera = next((c for c in camaras if "back" in str(c.lens_direction).lower()), camaras[0])
        await visor_camara.initialize(description=cam_trasera, resolution_preset=fc.ResolutionPreset.MEDIUM, enable_audio=False)
        page.update()
    except Exception:
        mostrar_toast(page, "Usa Galería en este dispositivo", NEON_AMBER)
## Parte 4
def construir_vista_fallas(page: ft.Page, ctx: dict) -> ft.Container:
    dd_turno = ft.Dropdown(
        label="Turno de Operación",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        options=[
            ft.dropdown.Option("1ro Diurno (8.0h)"),
            ft.dropdown.Option("2do Vespertino (7.5h)"),
            ft.dropdown.Option("3ro Nocturno (8.5h)"),
        ],
        value="1ro Diurno (8.0h)",
    )
    in_linea = ft.TextField(label="Línea / Máquina (ej. Línea 1 - Prensa)", border_color=BORDER_GLOW, focused_border_color=NEON_CYAN, prefix_icon=ft.Icons.MEMORY)
    dd_tipo = ft.Dropdown(
        label="Tipo de Falla",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        options=[
            ft.dropdown.Option("Mecánica"),
            ft.dropdown.Option("Eléctrica"),
            ft.dropdown.Option("Neumática"),
            ft.dropdown.Option("Control / PLC"),
            ft.dropdown.Option("Operación / Ajuste"),
        ],
        value="Mecánica",
    )
    in_desc = ft.TextField(label="Descripción de la falla / Pieza dañada retirada", multiline=True, min_lines=2, border_color=BORDER_GLOW, focused_border_color=NEON_CYAN)
    in_inicio = ft.TextField(label="Inicio (HH:MM)", hint_text="08:15", expand=True, border_color=BORDER_GLOW, focused_border_color=NEON_CYAN, prefix_icon=ft.Icons.ACCESS_TIME)
    in_entrega = ft.TextField(label="Entrega (HH:MM)", hint_text="09:00", expand=True, border_color=BORDER_GLOW, focused_border_color=NEON_CYAN, prefix_icon=ft.Icons.CHECK_CIRCLE_OUTLINE)
    in_cant_usada = ft.TextField(label="Cant.", value="0", width=80, keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    in_acciones = ft.TextField(label="Acciones correctivas realizadas", multiline=True, min_lines=2, border_color=BORDER_GLOW, focused_border_color=NEON_CYAN)
    in_tecnico = ft.TextField(label="Técnico responsable", border_color=BORDER_GLOW, focused_border_color=NEON_CYAN, prefix_icon=ft.Icons.ENGINEERING)
    prog_falla = ft.ProgressBar(visible=False, color=NEON_CYAN, bgcolor=CARD_BG)

    def enviar_reporte_falla(e):
        if not all([in_linea.value, in_desc.value, in_inicio.value, in_entrega.value, in_acciones.value, in_tecnico.value]):
            mostrar_toast(page, "Completa todos los campos obligatorios", NEON_AMBER)
            return
        try:
            t1 = datetime.strptime(in_inicio.value.strip(), "%H:%M")
            t2 = datetime.strptime(in_entrega.value.strip(), "%H:%M")
            if t2 < t1:
                mostrar_toast(page, "La hora de entrega debe ser mayor a inicio", NEON_AMBER)
                return
        except ValueError:
            mostrar_toast(page, "Formato de hora inválido. Usa HH:MM (ej. 14:30)", NEON_AMBER)
            return

        prog_falla.visible = True
        page.update()

        url_evidencia = ""
        if ctx["fotos"]["falla"]:
            try:
                url_evidencia = subir_foto_supabase(ctx["fotos"]["falla"], "falla")
            except Exception as ex:
                mostrar_toast(page, f"Aviso foto: {ex}", NEON_AMBER)

        dd_ref = ctx["dd_ref_usada"]
        cod_sel = dd_ref.value
        cant_sel = int(in_cant_usada.value or 0) if cod_sel != "NINGUNA" else 0
        texto_ref = "Ninguna"
        if cod_sel != "NINGUNA":
            for item in ctx["catalogo"]:
                if item["codigo"] == cod_sel:
                    texto_ref = f"{item['codigo']} - {item['nombre']}"
                    break
## Parte 5
        payload = {
            "fecha": datetime.now().strftime("%Y-%m-%d"),
            "turno": dd_turno.value,
            "linea_maquina": in_linea.value.strip(),
            "tipo_falla": dd_tipo.value,
            "descripcion_falla": in_desc.value.strip(),
            "hora_inicio": in_inicio.value.strip(),
            "hora_entrega": in_entrega.value.strip(),
            "acciones_tomadas": in_acciones.value.strip(),
            "tecnico": in_tecnico.value.strip(),
            "refaccion_usada": texto_ref,
            "cantidad_usada": cant_sel,
            "foto_evidencia_url": url_evidencia,
        }

        try:
            res = httpx.post(f"{REST_URL}/tiempos_muertos", json=payload, headers=get_headers(), timeout=12, verify=certifi.where())
            if res.status_code in (200, 201):
                if cod_sel != "NINGUNA" and cant_sel > 0:
                    for item in ctx["catalogo"]:
                        if item["codigo"] == cod_sel:
                            nuevo_stock = max(0, int(item.get("stock", 0)) - cant_sel)
                            httpx.patch(f"{REST_URL}/refacciones?codigo=eq.{cod_sel}", json={"stock": nuevo_stock}, headers=get_headers(), timeout=10, verify=certifi.where())
                            break
                minutos = int((t2 - t1).total_seconds() / 60)
                mostrar_toast(page, f"TELEMETRÍA ENVIADA ({minutos} min muertos)", NEON_GREEN)
                in_linea.value = in_desc.value = in_inicio.value = in_entrega.value = in_acciones.value = in_tecnico.value = ""
                dd_tipo.value = "Mecánica"
                dd_ref.value = "NINGUNA"
                in_cant_usada.value = "0"
                ctx["limpiar_foto"]("falla")
            else:
                mostrar_toast(page, f"Error Supabase: {res.text}", NEON_RED)
        except Exception as ex:
            mostrar_toast(page, f"Fallo de red: {ex}", NEON_RED)
        finally:
            prog_falla.visible = False
            page.update()

    return ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Container(
                    padding=14,
                    bgcolor=CARD_BG,
                    border_radius=14,
                    border=ft.Border.all(1, BORDER_GLOW),
                    content=ft.Column(
                        spacing=10,
                        controls=[
                            ft.Row([ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=NEON_CYAN), ft.Text("REGISTRO DE PARO Y EVIDENCIA", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN)]),
                            dd_turno, in_linea, dd_tipo, in_desc,
                            ft.Row([in_inicio, in_entrega], spacing=10),
                            ft.Row([ctx["dd_ref_usada"], in_cant_usada], spacing=10),
                            in_acciones, in_tecnico,
                            ctx["panel_foto_falla"],
                            prog_falla,
                            ft.Button("TRANSMITIR REPORTE A BITÁCORA", icon=ft.Icons.CLOUD_UPLOAD, on_click=enviar_reporte_falla, bgcolor=NEON_CYAN, color=BG_DARK, height=48, width=400),
                        ],
                    ),
                )
            ],
        ),
    )
## Parte 6
def cargar_catalogo_refacciones(page: ft.Page, ctx: dict, lista_ui: ft.Column, filtro: str = ""):
    lista_ui.controls.clear()
    try:
        res = httpx.get(f"{REST_URL}/refacciones?select=*&order=nombre.asc", headers=get_headers(), timeout=12, verify=certifi.where())
        if res.status_code != 200:
            mostrar_toast(page, f"Error inventario ({res.status_code})", NEON_RED)
            return

        ctx["catalogo"].clear()
        ctx["catalogo"].extend(res.json())

        opciones_dd = [ft.dropdown.Option("NINGUNA", "Ninguna (Solo ajuste/reparación)")]
        for item in ctx["catalogo"]:
            opciones_dd.append(ft.dropdown.Option(item["codigo"], f"{item['codigo']} - {item['nombre']} (Stock: {item.get('stock', 0)})"))
        ctx["dd_ref_usada"].options = opciones_dd

        for item in ctx["catalogo"]:
            texto_busq = f"{item.get('codigo', '')} {item.get('nombre', '')} {item.get('palabras_clave', '')} {item.get('categoria', '')}".lower()
            if filtro.lower() in texto_busq:
                stock_num = int(item.get("stock", 0))
                color_stock = NEON_GREEN if stock_num > 2 else (NEON_AMBER if stock_num > 0 else NEON_RED)
                foto_url = item.get("foto_url") or ""

                img_widget = (
                    ft.Image(src=foto_url, width=70, height=70, fit=ft.BoxFit.COVER, border_radius=10)
                    if foto_url
                    else ft.Container(width=70, height=70, border_radius=10, bgcolor="#0B1120", border=ft.Border.all(1, BORDER_GLOW), content=ft.Icon(ft.Icons.INVENTORY_2_OUTLINED, color=ft.Colors.GREY_600, size=28))
                )

                lista_ui.controls.append(
                    ft.Container(
                        padding=12,
                        bgcolor=CARD_BG,
                        border_radius=12,
                        border=ft.Border.all(1, BORDER_GLOW),
                        content=ft.Row(
                            spacing=12,
                            controls=[
                                img_widget,
                                ft.Column(
                                    spacing=3,
                                    expand=True,
                                    controls=[
                                        ft.Row(
                                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                            controls=[
                                                ft.Text(item["codigo"], weight=ft.FontWeight.BOLD, color=NEON_AMBER, size=13),
                                                ft.Container(padding=ft.Padding.symmetric(horizontal=8, vertical=2), border_radius=8, bgcolor="#0B1120", border=ft.Border.all(1, color_stock), content=ft.Text(f"STOCK: {stock_num}", size=11, weight=ft.FontWeight.BOLD, color=color_stock)),
                                            ],
                                        ),
                                        ft.Text(item["nombre"], weight=ft.FontWeight.BOLD, size=15, color=ft.Colors.WHITE),
                                        ft.Text(f"Ubicación: {item.get('ubicacion', 'N/A')} | Cat: {item.get('categoria', 'General')}", size=12, color=NEON_CYAN),
                                        ft.Text(f"Claves: {item.get('palabras_clave', '')}", size=11, color=ft.Colors.GREY_400),
                                    ],
                                ),
                            ],
                        ),
                    )
                )
    except Exception as ex:
        mostrar_toast(page, f"Error red catálogo: {ex}", NEON_RED)
    page.update()
## Parte 7 
def abrir_modal_nueva_refaccion(page: ft.Page, ctx: dict, al_guardar_cb):
    ref_cod = ft.TextField(label="Código (ej. VAL-015)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_nom = ft.TextField(label="Nombre del componente", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_cat = ft.TextField(label="Categoría", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_kw = ft.TextField(label="Palabras clave (coma)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_ubi = ft.TextField(label="Ubicación (ej. Gaveta B4)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_stk = ft.TextField(label="Stock inicial", value="1", keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)

    def cerrar_ref_dlg(ev):
        dlg_nueva_ref.open = False
        page.update()

    def guardar_ref_click(ev):
        if not ref_cod.value or not ref_nom.value:
            mostrar_toast(page, "Código y Nombre son obligatorios", NEON_AMBER)
            return
        url_foto = ""
        if ctx["fotos"]["refaccion"]:
            try:
                url_foto = subir_foto_supabase(ctx["fotos"]["refaccion"], "ref")
            except Exception as ex:
                mostrar_toast(page, f"Aviso foto: {ex}", NEON_AMBER)

        payload = {
            "codigo": ref_cod.value.strip().upper(),
            "nombre": ref_nom.value.strip(),
            "categoria": ref_cat.value.strip(),
            "palabras_clave": ref_kw.value.strip(),
            "ubicacion": ref_ubi.value.strip(),
            "stock": int(ref_stk.value or 0),
            "foto_url": url_foto,
        }
        res = httpx.post(f"{REST_URL}/refacciones", json=payload, headers=get_headers(), timeout=12, verify=certifi.where())
        if res.status_code in (200, 201):
            mostrar_toast(page, "COMPONENTE GUARDADO", NEON_GREEN)
            ctx["limpiar_foto"]("refaccion")
            cerrar_ref_dlg(None)
            al_guardar_cb()
        else:
            mostrar_toast(page, f"Error: {res.text}", NEON_RED)

    dlg_nueva_ref = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Text("ALTA DE REFACCIÓN", color=NEON_AMBER, weight=ft.FontWeight.BOLD, size=16),
        content=ft.Container(
            width=330,
            height=420,
            content=ft.Column(
                scroll=ft.ScrollMode.ADAPTIVE,
                spacing=8,
                controls=[
                    ref_cod, ref_nom, ref_cat, ref_kw, ref_ubi, ref_stk,
                    ctx["panel_foto_ref"],
                ],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=cerrar_ref_dlg),
            ft.Button("Guardar", bgcolor=NEON_AMBER, color=BG_DARK, on_click=guardar_ref_click),
        ],
    )
    page.overlay.append(dlg_nueva_ref)
    dlg_nueva_ref.open = True
    page.update()

## Parte 8
def abrir_modal_faltante_obsoleta(page: ft.Page, ctx: dict, al_enviar_cb):
    dd_esp = ft.Dropdown(label="Área / Especialidad", options=[ft.dropdown.Option("Eléctrico"), ft.dropdown.Option("Mecánico")], value="Eléctrico")
    dd_motivo = ft.Dropdown(
        label="Motivo del reporte",
        options=[
            ft.dropdown.Option("Agotada en Almacén (Stock 0)"),
            ft.dropdown.Option("Obsoleta / Descontinuada (Buscar reemplazo)"),
        ],
        value="Agotada en Almacén (Stock 0)",
    )
    in_tipo_ref = ft.TextField(label="Tipo de refacción (ej. Sensor, Relevador, Balero)")
    in_num_parte = ft.TextField(label="N° de Parte (ej. 3RT2015-1BB41)")
    in_num_modelo = ft.TextField(label="N° de Modelo / Serie (ej. Siemens Sirius S00)")
    in_desc_falt = ft.TextField(label="Descripción / Especificaciones (Voltaje, medida...)", multiline=True)
    in_maq_falt = ft.TextField(label="Línea / Máquina donde se ocupa")
    in_tec_falt = ft.TextField(label="Nombre del Técnico")

    def cerrar_falt(ev):
        dlg_falt.open = False
        page.update()

    def enviar_faltante(ev):
        if not all([in_tipo_ref.value, in_num_parte.value, in_num_modelo.value, in_tec_falt.value]):
            mostrar_toast(page, "Llena Tipo, N° Parte, N° Modelo y Técnico", NEON_AMBER)
            return

        url_f = ""
        if ctx["fotos"]["faltante"]:
            try:
                url_f = subir_foto_supabase(ctx["fotos"]["faltante"], "faltante")
            except Exception as ex:
                mostrar_toast(page, f"Aviso foto: {ex}", NEON_AMBER)

        payload_f = {
            "fecha": datetime.now().strftime("%Y-%m-%d"),
            "especialidad": dd_esp.value,
            "tipo_refaccion": in_tipo_ref.value.strip(),
            "numero_parte": in_num_parte.value.strip().upper(),
            "numero_modelo": in_num_modelo.value.strip().upper(),
            "descripcion": (in_desc_falt.value or "").strip(),
            "motivo": dd_motivo.value,
            "linea_maquina": (in_maq_falt.value or "").strip(),
            "tecnico": in_tec_falt.value.strip(),
            "foto_url": url_f,
        }
        res = httpx.post(f"{REST_URL}/solicitudes_refacciones", json=payload_f, headers=get_headers(), timeout=12, verify=certifi.where())
        if res.status_code in (200, 201):
            mostrar_toast(page, "AVISO DE FALTANTE / REEMPLAZO ENVIADO", NEON_GREEN)
            ctx["limpiar_foto"]("faltante")
            cerrar_falt(None)
            al_enviar_cb()
        else:
            mostrar_toast(page, f"Error: {res.text}", NEON_RED)

    dlg_falt = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Text("REPORTAR FALTANTE / OBSOLETA", color=NEON_RED, weight=ft.FontWeight.BOLD, size=15),
        content=ft.Container(
            width=335,
            height=440,
            content=ft.Column(
                scroll=ft.ScrollMode.ADAPTIVE,
                spacing=8,
                controls=[dd_esp, dd_motivo, in_tipo_ref, in_num_parte, in_num_modelo, in_desc_falt, in_maq_falt, in_tec_falt, ctx["panel_foto_falt"]],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=cerrar_falt),
            ft.Button("Enviar Aviso", bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=enviar_faltante),
        ],
    )
    page.overlay.append(dlg_falt)
    dlg_falt.open = True
    page.update()

## Parte 9
def cargar_alertas_almacen_ui(page: ft.Page, lista_alertas: ft.Column):
    lista_alertas.controls.clear()
    if not SESION_ADMIN["token"]:
        lista_alertas.controls.append(
            ft.Text("Inicia sesión como Supervisor para ver y surtir alertas activas.", size=11, color=ft.Colors.GREY_400)
        )
        page.update()
        return

    try:
        res = httpx.get(f"{REST_URL}/solicitudes_refacciones?select=*&estatus=neq.SURTIDA&order=id.desc", headers=get_headers(), timeout=12, verify=certifi.where())
        if res.status_code == 200:
            for a in res.json():
                es_obs = "Obsoleta" in a.get("motivo", "")
                col_tag = NEON_PURPLE if es_obs else NEON_RED

                def marcar_surtida(ev, id_alerta=a["id"]):
                    httpx.patch(f"{REST_URL}/solicitudes_refacciones?id=eq.{id_alerta}", json={"estatus": "SURTIDA"}, headers=get_headers(), timeout=10, verify=certifi.where())
                    mostrar_toast(page, "REEMPLAZO MARCADO COMO SURTIDO", NEON_GREEN)
                    cargar_alertas_almacen_ui(page, lista_alertas)

                lista_alertas.controls.append(
                    ft.Container(
                        padding=10,
                        bgcolor="#1A1025" if es_obs else "#231018",
                        border_radius=10,
                        border=ft.Border.all(1, col_tag),
                        content=ft.Column(
                            spacing=3,
                            controls=[
                                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(f"[{a.get('especialidad','')}] {a.get('motivo','').upper()}", size=11, weight=ft.FontWeight.BOLD, color=col_tag), ft.Text(a.get("fecha", ""), size=11, color=ft.Colors.GREY_400)]),
                                ft.Text(f"{a.get('tipo_refaccion','')} - {a.get('descripcion','')}", weight=ft.FontWeight.BOLD, size=13, color=ft.Colors.WHITE),
                                ft.Text(f"No. Parte: {a.get('numero_parte','N/A')} | Modelo: {a.get('numero_modelo','N/A')}", size=12, color=NEON_AMBER),
                                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(f"Pidió: {a.get('tecnico','')} ({a.get('linea_maquina','')})", size=11, color=ft.Colors.GREY_300), ft.TextButton("Marcar Surtida", on_click=marcar_surtida)]),
                            ],
                        ),
                    )
                )
    except Exception:
        pass
    page.update()

def construir_vista_almacen(page: ft.Page, ctx: dict) -> tuple[ft.Container, callable]:
    txt_buscar = ft.TextField(label="Buscar refacción por código o palabra clave", prefix_icon=ft.Icons.SEARCH, border_color=BORDER_GLOW, focused_border_color=NEON_AMBER, expand=True)
    lista_refacciones = ft.Column(spacing=10)
    lista_alertas = ft.Column(spacing=8)

    def refrescar_todo(e=None):
        cargar_catalogo_refacciones(page, ctx, lista_refacciones, txt_buscar.value or "")
        cargar_alertas_almacen_ui(page, lista_alertas)

    txt_buscar.on_submit = refrescar_todo

    vista = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row([txt_buscar, ft.IconButton(icon=ft.Icons.SEARCH, icon_color=NEON_AMBER, on_click=refrescar_todo)]),
                ft.Row(
                    [
                        ft.Button("+ Alta Refacción", icon=ft.Icons.ADD_CIRCLE, bgcolor=NEON_AMBER, color=BG_DARK, on_click=lambda e: pedir_login_supervisor(page, lambda: abrir_modal_nueva_refaccion(page, ctx, refrescar_todo)), expand=True),
                        ft.Button("Faltante / Obsoleta", icon=ft.Icons.REPORT_PROBLEM, bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda e: abrir_modal_faltante_obsoleta(page, ctx, refrescar_todo), expand=True),
                    ],
                    spacing=8,
                ),
                ft.Text("ALERTAS DE FALTANTES Y REEMPLAZOS ACTIVOS", size=12, weight=ft.FontWeight.BOLD, color=NEON_RED),
                lista_alertas,
                ft.Divider(color=BORDER_GLOW),
                ft.Text("INVENTARIO DISPONIBLE EN ALMACÉN", size=12, weight=ft.FontWeight.BOLD, color=NEON_AMBER),
                lista_refacciones,
            ],
        ),
    )
    return vista, refrescar_todo

## Parte 10
def abrir_editor_reporte_ui(page: ft.Page, reg: dict, al_guardar_cb):
    ed_turno = ft.Dropdown(
        label="Turno",
        options=[ft.dropdown.Option("1ro Diurno (8.0h)"), ft.dropdown.Option("2do Vespertino (7.5h)"), ft.dropdown.Option("3ro Nocturno (8.5h)")],
        value=reg.get("turno") or "1ro Diurno (8.0h)",
    )
    ed_linea = ft.TextField(label="Línea / Máquina", value=reg.get("linea_maquina", ""))
    ed_tipo = ft.Dropdown(
        label="Tipo de Falla",
        options=[ft.dropdown.Option("Mecánica"), ft.dropdown.Option("Eléctrica"), ft.dropdown.Option("Neumática"), ft.dropdown.Option("Control / PLC"), ft.dropdown.Option("Operación / Ajuste")],
        value=reg.get("tipo_falla", "Mecánica"),
    )
    ed_desc = ft.TextField(label="Descripción de falla", value=reg.get("descripcion_falla", ""), multiline=True)
    ed_inicio = ft.TextField(label="Inicio (HH:MM)", value=reg.get("hora_inicio", ""), expand=True)
    ed_entrega = ft.TextField(label="Entrega (HH:MM)", value=reg.get("hora_entrega", ""), expand=True)
    ed_acciones = ft.TextField(label="Acciones tomadas", value=reg.get("acciones_tomadas", ""), multiline=True)
    ed_tecnico = ft.TextField(label="Técnico", value=reg.get("tecnico", ""))

    def cerrar_ed(e):
        dlg_ed.open = False
        page.update()

    def guardar_edicion(e):
        try:
            t1 = datetime.strptime(ed_inicio.value.strip(), "%H:%M")
            t2 = datetime.strptime(ed_entrega.value.strip(), "%H:%M")
            if t2 < t1:
                mostrar_toast(page, "Entrega debe ser mayor a inicio", NEON_AMBER)
                return
        except ValueError:
            mostrar_toast(page, "Formato HH:MM inválido", NEON_AMBER)
            return

        payload_ed = {
            "turno": ed_turno.value,
            "linea_maquina": ed_linea.value.strip(),
            "tipo_falla": ed_tipo.value,
            "descripcion_falla": ed_desc.value.strip(),
            "hora_inicio": ed_inicio.value.strip(),
            "hora_entrega": ed_entrega.value.strip(),
            "acciones_tomadas": ed_acciones.value.strip(),
            "tecnico": ed_tecnico.value.strip(),
        }
        res = httpx.patch(f"{REST_URL}/tiempos_muertos?id=eq.{reg['id']}", json=payload_ed, headers=get_headers(), timeout=12, verify=certifi.where())
        if res.status_code in (200, 204):
            mostrar_toast(page, "REPORTE ACTUALIZADO EN BITÁCORA", NEON_GREEN)
            cerrar_ed(None)
            al_guardar_cb()
        else:
            mostrar_toast(page, f"Error al editar: {res.text}", NEON_RED)

    dlg_ed = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Text(f"EDITAR REPORTE #{reg['id']}", color=NEON_CYAN, weight=ft.FontWeight.BOLD, size=16),
        content=ft.Container(width=330, height=420, content=ft.Column(scroll=ft.ScrollMode.ADAPTIVE, spacing=8, controls=[ed_turno, ed_linea, ed_tipo, ed_desc, ft.Row([ed_inicio, ed_entrega], spacing=8), ed_acciones, ed_tecnico])),
        actions=[ft.TextButton("Cancelar", on_click=cerrar_ed), ft.Button("Guardar Cambios", bgcolor=NEON_CYAN, color=BG_DARK, on_click=guardar_edicion)],
    )
    page.overlay.append(dlg_ed)
    dlg_ed.open = True
    page.update()

## Parte 11
def construir_vista_historial(page: ft.Page) -> tuple[ft.Container, callable]:
    lista_historial = ft.Column(spacing=10)

    def cargar_historial(e=None):
        lista_historial.controls.clear()
        try:
            res = httpx.get(f"{REST_URL}/tiempos_muertos?select=*&order=id.desc&limit=20", headers=get_headers(), timeout=12, verify=certifi.where())
            if res.status_code != 200:
                mostrar_toast(page, "Requiere sesión de Supervisor para leer bitácora", NEON_RED)
                return

            for f in res.json():
                try:
                    mins = int((datetime.strptime(f["hora_entrega"], "%H:%M") - datetime.strptime(f["hora_inicio"], "%H:%M")).total_seconds() / 60)
                except Exception:
                    mins = 0
                badge_foto = (
                    ft.Container(padding=ft.Padding.symmetric(horizontal=8, vertical=3), border_radius=6, bgcolor="#064E3B", content=ft.Row([ft.Icon(ft.Icons.IMAGE, size=13, color=NEON_GREEN), ft.Text("CON FOTO", size=10, color=NEON_GREEN, weight=ft.FontWeight.BOLD)], spacing=4))
                    if (f.get("foto_evidencia_url") or "")
                    else ft.Container()
                )
                lista_historial.controls.append(
                    ft.Container(
                        padding=12,
                        bgcolor=CARD_BG,
                        border_radius=12,
                        border=ft.Border.all(1, BORDER_GLOW),
                        content=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(f"{f.get('fecha', '')} | {f.get('linea_maquina', '')}", weight=ft.FontWeight.BOLD, color=NEON_CYAN, size=14, expand=True), ft.IconButton(icon=ft.Icons.EDIT_NOTE, icon_color=NEON_AMBER, tooltip="Editar reporte", on_click=lambda ev, reg=f: abrir_editor_reporte_ui(page, reg, cargar_historial)), ft.Container(padding=ft.Padding.symmetric(horizontal=8, vertical=2), border_radius=8, bgcolor="#4C0519", border=ft.Border.all(1, NEON_RED), content=ft.Text(f"{mins} MIN", size=11, weight=ft.FontWeight.BOLD, color=NEON_RED))]),
                                ft.Text(f"Turno: {f.get('turno', '1ro Diurno (8.0h)')}", size=11, color=NEON_PURPLE),
                                ft.Text(f"Falla ({f.get('tipo_falla', '')}): {f.get('descripcion_falla', '')}", size=13, color=ft.Colors.WHITE),
                                ft.Text(f"Acción: {f.get('acciones_tomadas', '')}", size=12, color=ft.Colors.GREY_300),
                                ft.Text(f"Refacción: {f.get('refaccion_usada', 'Ninguna')} (Cant: {f.get('cantidad_usada', 0)})", size=12, color=NEON_AMBER),
                                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(f"Técnico: {f.get('tecnico', '')} ({f.get('hora_inicio', '')}-{f.get('hora_entrega', '')})", size=11, color=ft.Colors.GREY_400), badge_foto]),
                            ],
                        ),
                    )
                )
        except Exception as ex:
            mostrar_toast(page, f"Error historial: {ex}", NEON_RED)
        page.update()

    vista = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text("BITÁCORA EN VIVO (EDITABLE)", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN), ft.IconButton(icon=ft.Icons.REFRESH, icon_color=NEON_CYAN, on_click=cargar_historial)]),
                lista_historial,
            ],
        ),
    )
    return vista, cargar_historial

def construir_vista_kpis(page: ft.Page) -> tuple[ft.Container, callable]:
    dd_kpi_turno = ft.Dropdown(
        label="Calcular KPIs para Turno",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        options=[ft.dropdown.Option("TODOS", "Todos los Turnos (Promedio)"), ft.dropdown.Option("1ro Diurno (8.0h)", "1ro Diurno (8.0h)"), ft.dropdown.Option("2do Vespertino (7.5h)", "2do Vespertino (7.5h)"), ft.dropdown.Option("3ro Nocturno (8.5h)", "3ro Nocturno (8.5h)")],
        value="TODOS",
    )
    panel_kpis = ft.Column(spacing=10)

    def tarjeta_metrica(titulo: str, valor: str, sub: str, color: str):
        return ft.Container(padding=12, bgcolor=CARD_BG, border_radius=12, border=ft.Border.all(1, color), expand=True, content=ft.Column(spacing=2, controls=[ft.Text(titulo, size=11, color=ft.Colors.GREY_400, weight=ft.FontWeight.BOLD), ft.Text(valor, size=20, color=color, weight=ft.FontWeight.BOLD), ft.Text(sub, size=10, color=ft.Colors.GREY_300)]))

    def calcular_kpis(e=None):
        panel_kpis.controls.clear()
        try:
            fecha_limite = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
            res = httpx.get(f"{REST_URL}/tiempos_muertos?select=*&fecha=gte.{fecha_limite}&order=id.desc", headers=get_headers(), timeout=12, verify=certifi.where())
            if res.status_code != 200:
                mostrar_toast(page, "Requiere sesión de Supervisor para ver KPIs", NEON_RED)
                return
            registros = res.json()
            turno_sel = dd_kpi_turno.value
            if turno_sel != "TODOS":
                registros = [r for r in registros if (r.get("turno") or "1ro Diurno (8.0h)") == turno_sel]

            total_tm = 0.0
            fallas_desc, fallas_tipo, maquinas = [], [], []
            for r in registros:
                try:
                    total_tm += max(0.0, (datetime.strptime(r["hora_entrega"], "%H:%M") - datetime.strptime(r["hora_inicio"], "%H:%M")).total_seconds() / 60.0)
                except Exception:
                    pass
                fallas_desc.append(f"{r.get('linea_maquina', '')}: {r.get('descripcion_falla', '')}")
                fallas_tipo.append(r.get("tipo_falla", "General"))
                maquinas.append(r.get("linea_maquina", "Sin línea"))

            tiempo_plan = (TURNOS_MINUTOS.get(turno_sel, 480.0) if turno_sel != "TODOS" else 480.0) * 12
            num_fallas = len(registros)
            disp = max(0.0, ((tiempo_plan - total_tm) / tiempo_plan) * 100.0)
            oee_val = disp * 0.90
            mttr = (total_tm / num_fallas) if num_fallas > 0 else 0.0
            mtbf = ((tiempo_plan - total_tm) / num_fallas) if num_fallas > 0 else tiempo_plan
            top_falla = Counter(fallas_desc).most_common(1)[0] if fallas_desc else ("Sin fallas registradas", 0)
            top_tipo = Counter(fallas_tipo).most_common(1)[0] if fallas_tipo else ("N/A", 0)
            top_maq = Counter(maquinas).most_common(1)[0] if maquinas else ("N/A", 0)

            panel_kpis.controls.extend([
                ft.Row([tarjeta_metrica("OEE QUINCENAL", f"{oee_val:.1f}%", "Disp x 90% Rend/Cal", NEON_CYAN), tarjeta_metrica("DISPONIBILIDAD", f"{disp:.1f}%", f"{int(total_tm)} min muertos", NEON_GREEN)], spacing=10),
                ft.Row([tarjeta_metrica("MTTR (REPARACIÓN)", f"{mttr:.1f} min", "Promedio por falla", NEON_AMBER), tarjeta_metrica("MTBF (CONFIABILIDAD)", f"{mtbf:.0f} min", f"{num_fallas} paros en 14d", NEON_PURPLE)], spacing=10),
                ft.Container(padding=14, bgcolor="#1F1226", border_radius=12, border=ft.Border.all(1.5, NEON_RED), content=ft.Column(spacing=6, controls=[ft.Row([ft.Icon(ft.Icons.REPEAT_ON, color=NEON_RED), ft.Text("FALLA MÁS REPETITIVA (14D)", weight=ft.FontWeight.BOLD, size=12, color=NEON_RED)]), ft.Text(f"Evento: {top_falla[0]} ({top_falla[1]} veces)", size=14, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE), ft.Text(f"Categoría crítica: {top_tipo[0]} ({top_tipo[1]} eventos)", size=12, color=NEON_AMBER), ft.Text(f"Equipo con más paros: {top_maq[0]} ({top_maq[1]} paros)", size=12, color=NEON_CYAN)])),
            ])
        except Exception as ex:
            mostrar_toast(page, f"Error KPIs: {ex}", NEON_RED)
        page.update()

    dd_kpi_turno.on_select = calcular_kpis
    vista = ft.Container(padding=14, content=ft.Column(spacing=12, controls=[ft.Text("INDICADORES DE SUPERVISIÓN (ÚLTIMOS 14 DÍAS)", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN), dd_kpi_turno, panel_kpis]))
    return vista, calcular_kpis

## Parte 12
def abrir_detalle_sop_ui(page: ft.Page, ctx: dict, sop: dict):
    pasos = sop.get("pasos_json") or []
    if isinstance(pasos, str):
        try:
            pasos = json.loads(pasos)
        except Exception:
            pasos = []

    controles_pasos = [
        ft.Container(
            padding=10,
            bgcolor="#0B1120",
            border_radius=8,
            border=ft.Border.all(1, NEON_AMBER),
            content=ft.Column(
                spacing=3,
                controls=[
                    ft.Text(f"Línea: {sop.get('linea', '')} | Máquina: {sop.get('maquina', '')}", size=12, color=NEON_CYAN, weight=ft.FontWeight.BOLD),
                    ft.Text(f"EPP Obligatorio: {sop.get('epp', '')}", size=12, color=NEON_AMBER),
                    ft.Text(f"Elaboró: {sop.get('elaboro', '')} | VoBo: {sop.get('vobo', '')}", size=11, color=NEON_GREEN),
                ],
            ),
        )
    ]

    video_link = (sop.get("video_url") or "").strip()
    if video_link:
        controles_pasos.append(
            ft.Button("VER VIDEO DEMOSTRACIÓN", icon=ft.Icons.PLAY_CIRCLE_FILL, bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda e, url=video_link: page.run_task(ctx["abrir_url"], url), width=320)
        )

    for idx, p in enumerate(pasos, start=1):
        foto_p = p.get("foto_url") or ""
        controles_pasos.append(
            ft.Container(
                padding=10,
                bgcolor="#0F172A",
                border_radius=10,
                border=ft.Border.all(1, BORDER_GLOW),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Text(f"PASO {idx}", weight=ft.FontWeight.BOLD, color=NEON_PURPLE, size=13),
                        ft.Text(p.get("texto", ""), size=13, color=ft.Colors.WHITE),
                        ft.Image(src=foto_p, width=290, height=180, fit=ft.BoxFit.COVER, border_radius=8) if foto_p else ft.Container(),
                    ],
                ),
            )
        )

    def cerrar_sop(e):
        dlg_ver_sop.open = False
        page.update()

    dlg_ver_sop = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Text(sop.get("titulo", "Instrucción"), color=NEON_PURPLE, weight=ft.FontWeight.BOLD, size=16),
        content=ft.Container(width=340, height=450, content=ft.Column(scroll=ft.ScrollMode.ADAPTIVE, spacing=10, controls=controles_pasos)),
        actions=[ft.TextButton("Cerrar Instrucción", on_click=cerrar_sop)],
    )
    page.overlay.append(dlg_ver_sop)
    dlg_ver_sop.open = True
    page.update()

## Parte 13
def abrir_creador_sop_ui(page: ft.Page, ctx: dict, al_publicar_cb):
    pasos_temp = []
    sop_titulo = ft.TextField(label="Título de la Instrucción")
    sop_linea = ft.TextField(label="Línea")
    sop_maq = ft.TextField(label="Máquina")
    sop_epp = ft.TextField(label="EPP Requerido (ej. Guantes, Lentes)")
    sop_video = ft.TextField(label="Enlace Video Demostración (YouTube / Drive)")
    sop_elaboro = ft.TextField(label="Elaboró (Nombre)")
    sop_vobo = ft.TextField(label="VoBo (Autorizó)")
    in_paso_txt = ft.TextField(label="Descripción del paso a agregar", multiline=True)
    col_pasos = ft.Column(spacing=4)

    def agregar_paso_lista(ev):
        if not in_paso_txt.value:
            mostrar_toast(page, "Escribe la instrucción del paso", NEON_AMBER)
            return
        url_p = ""
        if ctx["fotos"]["sop_paso"]:
            try:
                url_p = subir_foto_supabase(ctx["fotos"]["sop_paso"], "sop")
            except Exception as ex:
                mostrar_toast(page, f"Aviso foto paso: {ex}", NEON_AMBER)
        num = len(pasos_temp) + 1
        pasos_temp.append({"texto": in_paso_txt.value.strip(), "foto_url": url_p})
        col_pasos.controls.append(ft.Text(f"Paso {num}: {in_paso_txt.value.strip()} {'[Con Foto]' if url_p else ''}", size=11, color=NEON_GREEN))
        in_paso_txt.value = ""
        ctx["limpiar_foto"]("sop_paso")
        page.update()

    def cerrar_creador(ev):
        dlg_crear.open = False
        page.update()

    def publicar_sop(ev):
        if not all([sop_titulo.value, sop_linea.value, sop_maq.value, sop_epp.value, sop_elaboro.value, sop_vobo.value]) or not pasos_temp:
            mostrar_toast(page, "Completa encabezados y agrega al menos 1 paso", NEON_AMBER)
            return
        payload = {"titulo": sop_titulo.value.strip(), "linea": sop_linea.value.strip(), "maquina": sop_maq.value.strip(), "epp": sop_epp.value.strip(), "pasos_json": pasos_temp, "video_url": (sop_video.value or "").strip(), "elaboro": sop_elaboro.value.strip(), "vobo": sop_vobo.value.strip()}
        res = httpx.post(f"{REST_URL}/instrucciones_trabajo", json=payload, headers=get_headers(), timeout=15, verify=certifi.where())
        if res.status_code in (200, 201):
            mostrar_toast(page, "INSTRUCCIÓN PUBLICADA PARA TÉCNICOS", NEON_GREEN)
            cerrar_creador(None)
            al_publicar_cb()
        else:
            mostrar_toast(page, f"Error al guardar SOP: {res.text}", NEON_RED)

    dlg_crear = ft.AlertDialog(
        modal=True,
        bgcolor=CARD_BG,
        title=ft.Text("CREAR INSTRUCCIÓN DE TRABAJO", color=NEON_PURPLE, weight=ft.FontWeight.BOLD, size=15),
        content=ft.Container(width=340, height=460, content=ft.Column(scroll=ft.ScrollMode.ADAPTIVE, spacing=8, controls=[sop_titulo, sop_linea, sop_maq, sop_epp, sop_video, sop_elaboro, sop_vobo, ft.Divider(color=NEON_PURPLE), ft.Text("PASOS ENUMERADOS CON EVIDENCIA", size=12, weight=ft.FontWeight.BOLD, color=NEON_PURPLE), in_paso_txt, ctx["panel_foto_sop"], ft.Button("+ Agregar Paso a la Lista", icon=ft.Icons.ADD, on_click=agregar_paso_lista, width=320), col_pasos])),
        actions=[ft.TextButton("Cancelar", on_click=cerrar_creador), ft.Button("Publicar SOP", bgcolor=NEON_PURPLE, color=BG_DARK, on_click=publicar_sop)],
    )
    page.overlay.append(dlg_crear)
    dlg_crear.open = True
    page.update()

def construir_vista_sops(page: ft.Page, ctx: dict) -> tuple[ft.Container, callable]:
    txt_buscar_sop = ft.TextField(label="Buscar SOP por título, línea o máquina", prefix_icon=ft.Icons.MENU_BOOK, border_color=BORDER_GLOW, focused_border_color=NEON_PURPLE, expand=True)
    lista_sops = ft.Column(spacing=10)

    def cargar_sops(e=None):
        lista_sops.controls.clear()
        filtro = (txt_buscar_sop.value or "").lower()
        try:
            res = httpx.get(f"{REST_URL}/instrucciones_trabajo?select=*&order=id.desc", headers=get_headers(), timeout=12, verify=certifi.where())
            if res.status_code == 200:
                for s in res.json():
                    if filtro in f"{s.get('titulo', '')} {s.get('linea', '')} {s.get('maquina', '')}".lower():
                        lista_sops.controls.append(
                            ft.Container(
                                padding=12, bgcolor=CARD_BG, border_radius=12, border=ft.Border.all(1, NEON_PURPLE),
                                on_click=lambda ev, item=s: abrir_detalle_sop_ui(page, ctx, item),
                                content=ft.Column(spacing=4, controls=[ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(s.get("titulo", ""), weight=ft.FontWeight.BOLD, color=NEON_PURPLE, size=15, expand=True), ft.Icon(ft.Icons.ARROW_FORWARD_IOS, size=14, color=NEON_CYAN)]), ft.Text(f"Línea: {s.get('linea', '')} | Máquina: {s.get('maquina', '')}", size=12, color=NEON_CYAN), ft.Text(f"EPP: {s.get('epp', '')}", size=11, color=NEON_AMBER), ft.Text(f"Elaboró: {s.get('elaboro', '')} | VoBo: {s.get('vobo', '')}", size=11, color=ft.Colors.GREY_400)]),
                            )
                        )
        except Exception as ex:
            mostrar_toast(page, f"Error SOPs: {ex}", NEON_RED)
        page.update()

    txt_buscar_sop.on_submit = cargar_sops
    vista = ft.Container(padding=14, content=ft.Column(spacing=12, controls=[ft.Row([txt_buscar_sop, ft.IconButton(icon=ft.Icons.SEARCH, icon_color=NEON_PURPLE, on_click=cargar_sops)]), ft.Button("CREAR INSTRUCCIÓN (SOLO SUPERVISOR)", icon=ft.Icons.LOCK_OUTLINE, bgcolor=NEON_PURPLE, color=BG_DARK, on_click=lambda e: pedir_login_supervisor(page, lambda: abrir_creador_sop_ui(page, ctx, cargar_sops)), width=400), lista_sops]))
    return vista, cargar_sops

## Parte 14
def calcular_dias_lft_mexico(fecha_ing_str: str) -> tuple[int, str]:
    try:
        f_ing = datetime.strptime(fecha_ing_str.strip(), "%Y-%m-%d").date()
        hoy = datetime.now().date()
        anios = max(1, hoy.year - f_ing.year - ((hoy.month, hoy.day) < (f_ing.month, f_ing.day)))
        tabla = {1: 12, 2: 14, 3: 16, 4: 18, 5: 20}
        dias = tabla.get(anios, 20 + ((anios - 5) // 5 + 1) * 2)
        prox = f_ing.replace(year=hoy.year if (f_ing.month, f_ing.day) >= (hoy.month, hoy.day) else hoy.year + 1)
        return dias, prox.strftime("%Y-%m-%d")
    except Exception:
        return 12, "Fecha inválida"

def abrir_autorizador_vacaciones_ui(page: ft.Page, ctx: dict, sol: dict, tecnicos_cache: list, al_decidir_cb):
    opciones_cubre = [ft.dropdown.Option(t["nombre"], f"{t['nombre']} ({t.get('turno','')})") for t in tecnicos_cache if t["nombre"] != sol["tecnico_nombre"]]
    opciones_cubre.insert(0, ft.dropdown.Option("Sin asignar", "Sin asignar cobertura"))
    dd_cubre = ft.Dropdown(label="Técnico asignado para cubrir", options=opciones_cubre, value="Sin asignar")
    in_nota = ft.TextField(label="Nota / Acuerdo de cobertura", hint_text="Ej. Cubre guardia 1er turno")

    def cerrar_aut(e):
        dlg_aut.open = False
        page.update()

    def procesar_decision(nuevo_estatus: str):
        cubre_nom = dd_cubre.value
        nota = in_nota.value.strip()
        res_patch = httpx.patch(f"{REST_URL}/vacaciones?id=eq.{sol['id']}", json={"estatus": nuevo_estatus, "tecnico_cubre": cubre_nom, "nota_admin": nota}, headers=get_headers(), timeout=12, verify=certifi.where())
        if res_patch.status_code in (200, 204):
            if nuevo_estatus == "AUTORIZADA":
                for t in tecnicos_cache:
                    if t["nombre"] == sol["tecnico_nombre"]:
                        nuevo_saldo = int(t.get("dias_disponibles", 12)) - int(sol.get("total_dias", 0))
                        httpx.patch(f"{REST_URL}/tecnicos_dir?nombre=eq.{sol['tecnico_nombre']}", json={"dias_disponibles": nuevo_saldo}, headers=get_headers(), timeout=10, verify=certifi.where())
                        break
            mostrar_toast(page, f"SOLICITUD {nuevo_estatus}", NEON_GREEN if nuevo_estatus == "AUTORIZADA" else NEON_RED)
            cerrar_aut(None)
            al_decidir_cb()

            tel_limpio = "".join(filter(str.isdigit, str(sol.get("telefono", ""))))
            if len(tel_limpio) == 10:
                tel_limpio = f"52{tel_limpio}"
            dias_txt = ", ".join(sol.get("dias_solicitados") or [])
            msg_wa = f"Hola {sol['tecnico_nombre']}, tus vacaciones ({dias_txt}) han sido *{nuevo_estatus}*. Cubre: *{cubre_nom}*. {nota}"
            if tel_limpio:
                page.run_task(ctx["abrir_url"], f"https://wa.me{tel_limpio}?text={msg_wa.replace(' ', '%20')}")
        else:
            mostrar_toast(page, f"Error: {res_patch.text}", NEON_RED)

    alerta = ft.Text(f"⚠️ ALERTA: {sol.get('dias_en_contra', 0)} día(s) EN CONTRA.", color=NEON_RED, weight=ft.FontWeight.BOLD, size=12) if int(sol.get("dias_en_contra", 0)) > 0 else ft.Text("Saldo suficiente.", color=NEON_GREEN, size=12)
    dlg_aut = ft.AlertDialog(
        modal=True, bgcolor=CARD_BG,
        title=ft.Text(f"VACACIONES - {sol['tecnico_nombre']}", color=NEON_GREEN, weight=ft.FontWeight.BOLD, size=15),
        content=ft.Container(width=330, height=290, content=ft.Column(scroll=ft.ScrollMode.ADAPTIVE, spacing=8, controls=[ft.Text(f"Días ({sol['total_dias']}): {', '.join(sol.get('dias_solicitados') or [])}", size=12, color=ft.Colors.WHITE), alerta, dd_cubre, in_nota])),
        actions=[ft.TextButton("Cerrar", on_click=cerrar_aut), ft.Button("Rechazar", bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda e: procesar_decision("RECHAZADA")), ft.Button("Autorizar y Avisar", bgcolor=NEON_GREEN, color=BG_DARK, on_click=lambda e: procesar_decision("AUTORIZADA"))],
    )
    page.overlay.append(dlg_aut)
    dlg_aut.open = True
    page.update()

## Parte 15
def construir_vista_vacaciones(page: ft.Page, ctx: dict) -> tuple[ft.Container, callable]:
    dias_sel = []
    tecnicos_cache = []
    dd_tec = ft.Dropdown(label="Técnico registrado (o Nuevo)", border_color=BORDER_GLOW, options=[ft.dropdown.Option("NUEVO", "+ Registrarme por primera vez")], value="NUEVO")
    in_nom = ft.TextField(label="Nombre completo", border_color=BORDER_GLOW)
    in_nomina = ft.TextField(label="No. Nómina", expand=True, border_color=BORDER_GLOW)
    in_tel = ft.TextField(label="WhatsApp (10 dígitos)", keyboard_type=ft.KeyboardType.PHONE, expand=True, border_color=BORDER_GLOW)
    in_ing = ft.TextField(label="Ingreso (YYYY-MM-DD)", hint_text="2024-05-15", expand=True, border_color=BORDER_GLOW)
    in_saldo = ft.TextField(label="Días Disp.", value="12", width=110, keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW)
    dd_turno = ft.Dropdown(label="Turno", border_color=BORDER_GLOW, options=[ft.dropdown.Option("1ro Diurno (8.0h)"), ft.dropdown.Option("2do Vespertino (7.5h)"), ft.dropdown.Option("3ro Nocturno (8.5h)")], value="1ro Diurno (8.0h)")
    lbl_saldo = ft.Text("Saldo: 12 días | Próx. aniversario: N/A", size=12, color=NEON_CYAN, weight=ft.FontWeight.BOLD)
    col_chips = ft.Row(wrap=True, spacing=6)
    lbl_tot = ft.Text("Días seleccionados: 0", size=12, color=NEON_AMBER, weight=ft.FontWeight.BOLD)
    lista_sol = ft.Column(spacing=10)

    def refrescar_chips():
        dias_sel.sort()
        col_chips.controls = [ft.Chip(label=ft.Text(d, size=11), bgcolor="#1E293B", on_delete=lambda e, f=d: (dias_sel.remove(f), refrescar_chips())) for d in dias_sel]
        rest = int(in_saldo.value or 0) - len(dias_sel)
        lbl_tot.value = f"Seleccionados: {len(dias_sel)}d | {'EN CONTRA: ' + str(abs(rest)) + 'd' if rest < 0 else 'Quedarían ' + str(rest) + 'd'}"
        lbl_tot.color = NEON_RED if rest < 0 else NEON_GREEN
        page.update()

    def upd_saldo(e=None):
        if in_ing.value and len(in_ing.value.strip()) == 10:
            ley, prox = calcular_dias_lft_mexico(in_ing.value)
            if dd_tec.value == "NUEVO":
                in_saldo.value = str(ley)
            lbl_saldo.value = f"Saldo: {in_saldo.value}d | Por ley ({ley}d) - Aniv: {prox}"
        refrescar_chips()

    def al_elegir_tec(e):
        for t in tecnicos_cache:
            if t["nombre"] == dd_tec.value:
                in_nom.value = t["nombre"]
                in_nomina.value = t.get("nomina", "")
                in_tel.value = t.get("telefono", "")
                in_ing.value = t.get("fecha_ingreso") or ""
                in_saldo.value = str(t.get("dias_disponibles", 12))
                dd_turno.value = t.get("turno") or "1ro Diurno (8.0h)"
                break
        upd_saldo()

    in_ing.on_change = in_saldo.on_change = upd_saldo
    dd_tec.on_select = al_elegir_tec

    dp_dia = ft.DatePicker(on_change=lambda e: (dias_sel.append(e.control.value.strftime("%Y-%m-%d")) if e.control.value and e.control.value.strftime("%Y-%m-%d") not in dias_sel else None, refrescar_chips()))
    dp_rng = ft.DateRangePicker(on_change=lambda e: ([dias_sel.append((e.control.start_value + timedelta(days=i)).strftime("%Y-%m-%d")) for i in range((e.control.end_value - e.control.start_value).days + 1) if (e.control.start_value + timedelta(days=i)).strftime("%Y-%m-%d") not in dias_sel] if e.control.start_value and e.control.end_value else None, refrescar_chips()))
    page.overlay.extend([dp_dia, dp_rng])

    def cargar_vac(e=None):
        lista_sol.controls.clear()
        try:
            rt = httpx.get(f"{REST_URL}/tecnicos_dir?select=*&order=nombre.asc", headers=get_headers(), timeout=10, verify=certifi.where())
            if rt.status_code == 200:
                tecnicos_cache[:] = rt.json()
                dd_tec.options = [ft.dropdown.Option("NUEVO", "+ Registrarme por primera vez")] + [ft.dropdown.Option(t["nombre"], f"{t['nombre']} ({t.get('dias_disponibles', 12)}d)") for t in tecnicos_cache]
            if not SESION_ADMIN["token"]:
                lista_sol.controls.append(ft.Text("Inicia sesión como Supervisor para revisar y autorizar solicitudes.", size=12, color=ft.Colors.GREY_400))
                page.update()
                return
            rv = httpx.get(f"{REST_URL}/vacaciones?select=*&order=id.desc&limit=25", headers=get_headers(), timeout=12, verify=certifi.where())
            if rv.status_code == 200:
                for s in rv.json():
                    est = s.get("estatus", "PENDIENTE")
                    col = NEON_GREEN if est == "AUTORIZADA" else (NEON_RED if est == "RECHAZADA" else NEON_AMBER)
                    lista_sol.controls.append(ft.Container(padding=12, bgcolor=CARD_BG, border_radius=12, border=ft.Border.all(1, col), content=ft.Column(spacing=4, controls=[ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(f"{s.get('tecnico_nombre','')} ({s.get('turno','')})", weight=ft.FontWeight.BOLD, size=14, expand=True), ft.Text(est, color=col, weight=ft.FontWeight.BOLD, size=11)]), ft.Text(f"Días ({s.get('total_dias',0)}): {', '.join(s.get('dias_solicitados') or [])}", size=12, color=NEON_CYAN), ft.Text(f"Cubre: {s.get('tecnico_cubre','Sin asignar')} | {s.get('nota_admin','')}", size=12, color=NEON_AMBER), ft.Button("Gestionar (Admin)", icon=ft.Icons.ADMIN_PANEL_SETTINGS, on_click=lambda ev, item=s: pedir_login_supervisor(page, lambda: abrir_autorizador_vacaciones_ui(page, ctx, item, tecnicos_cache, cargar_vac)), height=34)])))
        except Exception as ex:
            mostrar_toast(page, f"Error vacaciones: {ex}", NEON_RED)
        page.update()

    def enviar_vac(e):
        if not in_nom.value.strip() or not in_tel.value.strip() or not dias_sel:
            mostrar_toast(page, "Llena nombre, WhatsApp y elige al menos 1 día", NEON_AMBER)
            return
        ptec = {"nombre": in_nom.value.strip(), "nomina": in_nomina.value.strip(), "turno": dd_turno.value, "telefono": in_tel.value.strip(), "dias_disponibles": int(in_saldo.value or 0)}
        if len(in_ing.value.strip()) == 10:
            ptec["fecha_ingreso"] = in_ing.value.strip()
        httpx.post(f"{REST_URL}/tecnicos_dir?on_conflict=nombre", json=ptec, headers=get_headers("resolution=merge-duplicates"), timeout=10, verify=certifi.where())
        en_contra = max(0, len(dias_sel) - int(in_saldo.value or 0))
        rp = httpx.post(f"{REST_URL}/vacaciones", json={"tecnico_nombre": in_nom.value.strip(), "nomina": in_nomina.value.strip(), "turno": dd_turno.value, "telefono": in_tel.value.strip(), "dias_solicitados": list(dias_sel), "total_dias": len(dias_sel), "dias_en_contra": en_contra, "estatus": "PENDIENTE"}, headers=get_headers(), timeout=12, verify=certifi.where())
        if rp.status_code in (200, 201):
            mostrar_toast(page, "SOLICITUD ENVIADA AL SUPERVISOR", NEON_GREEN)
            dias_sel.clear()
            refrescar_chips()
            cargar_vac()

    vista = ft.Container(padding=14, content=ft.Column(spacing=12, controls=[ft.Container(padding=14, bgcolor=CARD_BG, border_radius=14, border=ft.Border.all(1, BORDER_GLOW), content=ft.Column(spacing=10, controls=[ft.Text("SOLICITUD Y SALDO DE VACACIONES", weight=ft.FontWeight.BOLD, size=14, color=NEON_GREEN), dd_tec, in_nom, ft.Row([in_nomina, in_tel], spacing=8), ft.Row([in_ing, in_saldo], spacing=8), dd_turno, lbl_saldo, ft.Row([ft.Button("+ Día Suelto", icon=ft.Icons.TODAY, on_click=lambda e: (setattr(dp_dia, "open", True), page.update()), expand=True), ft.Button("+ Semana", icon=ft.Icons.DATE_RANGE, bgcolor=NEON_CYAN, color=BG_DARK, on_click=lambda e: (setattr(dp_rng, "open", True), page.update()), expand=True)], spacing=8), col_chips, lbl_tot, ft.Button("SOLICITAR VACACIONES", icon=ft.Icons.SEND, bgcolor=NEON_GREEN, color=BG_DARK, on_click=enviar_vac, height=46, width=400)])), ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text("SOLICITUDES DEL EQUIPO", weight=ft.FontWeight.BOLD, size=13, color=NEON_CYAN), ft.IconButton(icon=ft.Icons.REFRESH, icon_color=NEON_CYAN, on_click=cargar_vac)]), lista_sol]))
    return vista, cargar_vac
async def main(page: ft.Page):
    page.title = "MTTO BIELAS OS v3.1"
    page.bgcolor = BG_DARK
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.scroll = ft.ScrollMode.ADAPTIVE

    url_launcher = ft.UrlLauncher()
    pickers = {k: ft.FilePicker() for k in ("falla", "refaccion", "sop_paso", "faltante")}
    lbls = {k: ft.Text("Sin foto adjunta", size=12, color=ft.Colors.GREY_400) for k in pickers}
    imgs = {k: ft.Image(src="", width=75, height=75, fit=ft.BoxFit.COVER, border_radius=8, visible=False) for k in pickers}

    ctx = {
        "fotos": {k: "" for k in pickers},
        "catalogo": [],
        "dd_ref_usada": ft.Dropdown(
            label="Refacción instalada",
            options=[ft.dropdown.Option("NINGUNA", "Ninguna")],
            value="NINGUNA",
            expand=True,
        ),
        "abrir_url": lambda u: url_launcher.launch_url(u),
    }

    def aplicar_img(dest: str, ruta: str, nom: str):
        ctx["fotos"][dest] = ruta
        lbls[dest].value = f"Listo: {nom}"
        lbls[dest].color = NEON_CYAN
        imgs[dest].src = ruta
        imgs[dest].visible = True
        page.update()

    def limpiar_foto(dest: str):
        ctx["fotos"][dest] = ""
        lbls[dest].value = "Sin foto adjunta"
        lbls[dest].color = ft.Colors.GREY_400
        imgs[dest].visible = False
        page.update()

    ctx["limpiar_foto"] = limpiar_foto

    async def elegir_galeria(dest: str):
        archivos = await pickers[dest].pick_files(allow_multiple=False, file_type=ft.FilePickerFileType.IMAGE)
        if archivos and archivos[0].path:
            aplicar_img(dest, archivos[0].path, archivos[0].name)

    for k, key_ctx in [("falla", "panel_foto_falla"), ("refaccion", "panel_foto_ref"), ("sop_paso", "panel_foto_sop"), ("faltante", "panel_foto_falt")]:
        ctx[key_ctx] = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Column([
                    ft.Row([
                        ft.Button("Cámara", icon=ft.Icons.CAMERA_ALT, bgcolor=NEON_CYAN, color=BG_DARK, on_click=lambda e, d=k: page.run_task(ejecutar_camara_directa, page, d, aplicar_img)),
                        ft.Button("Galería", icon=ft.Icons.PHOTO_LIBRARY, on_click=lambda e, d=k: page.run_task(elegir_galeria, d)),
                    ]),
                    lbls[k],
                ], expand=True),
                imgs[k],
            ],
        )

    v_fallas = construir_vista_fallas(page, ctx)
    v_alm, ref_alm = construir_vista_almacen(page, ctx)
    v_hist, ref_hist = construir_vista_historial(page)
    v_kpi, ref_kpi = construir_vista_kpis(page)
    v_sop, ref_sop = construir_vista_sops(page, ctx)
    v_vac, ref_vac = construir_vista_vacaciones(page, ctx)

    header = ft.Container(
        padding=14,
        bgcolor="#0F172A",
        border=ft.Border.only(bottom=ft.BorderSide(1.5, NEON_CYAN)),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row([ft.Icon(ft.Icons.PRECISION_MANUFACTURING, color=NEON_CYAN, size=26), ft.Text("MTTO BIELAS OS v3.1", size=17, weight=ft.FontWeight.BOLD)]),
                ft.IconButton(icon=ft.Icons.ADMIN_PANEL_SETTINGS, icon_color=NEON_AMBER, tooltip="Login Supervisor", on_click=lambda e: pedir_login_supervisor(page, lambda: None)),
            ],
        ),
    )
    cont = ft.Container(content=v_fallas)

    def cambiar_tab(e):
        i = e.control.selected_index
        cont.content = [v_fallas, v_alm, v_hist, v_kpi, v_sop, v_vac][i]
        if i in (0, 1):
            ref_alm()
        elif i == 2:
            pedir_login_supervisor(page, ref_hist)
        elif i == 3:
            pedir_login_supervisor(page, ref_kpi)
        elif i == 4:
            ref_sop()
        elif i == 5:
            ref_vac()
        page.update()

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#0B1120",
        selected_index=0,
        on_change=cambiar_tab,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.BOLT, label="Reportar"),
            ft.NavigationBarDestination(icon=ft.Icons.INVENTORY, label="Almacén"),
            ft.NavigationBarDestination(icon=ft.Icons.EDIT_DOCUMENT, label="Bitácora"),
            ft.NavigationBarDestination(icon=ft.Icons.ANALYTICS, label="KPIs/OEE"),
            ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK, label="SOPs"),
            ft.NavigationBarDestination(icon=ft.Icons.BEACH_ACCESS, label="Vacaciones"),
        ],
    )
    page.add(ft.Column(spacing=0, controls=[header, cont]))
    ref_alm()

if __name__ == "__main__":
    ft.run(main)
