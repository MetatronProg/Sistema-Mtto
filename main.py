import os
import json
import time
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

SUPABASE_URL = "https://whbevavpzioiosbiputd.supabase.co"
REST_URL = f"{SUPABASE_URL}/rest/v1"
STORAGE_URL = f"{SUPABASE_URL}/storage/v1/object/evidencias"
SUPABASE_KEY = "sb_publishable_h8yuMiOkpJhScsca2t-wdQ_rbfiBvZz"
NIP_SUPERVISOR = "561834927"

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

def subir_foto_supabase(ruta_local: str, prefijo: str) -> str:
    if not ruta_local or not os.path.exists(ruta_local):
        return ""
    ext = os.path.splitext(ruta_local)[1].lower() or ".jpg"
    nombre_archivo = f"{prefijo}_{int(time.time())}{ext}"
    mime = "image/png" if ext == ".png" else "image/jpeg"
    headers_up = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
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
async def main(page: ft.Page):
    page.title = "MTTO BIELAS OS v3.0"
    page.bgcolor = BG_DARK
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.scroll = ft.ScrollMode.ADAPTIVE

    estado_fotos = {"falla": "", "refaccion": "", "sop_paso": ""}
    catalogo_cache = []
    pasos_sop_temp = []

    def toast(texto: str, color: str = NEON_GREEN):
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

    picker_falla = ft.FilePicker()
    picker_ref = ft.FilePicker()
    picker_sop = ft.FilePicker()

    lbl_foto_falla = ft.Text("Sin evidencia adjunta", size=12, color=ft.Colors.GREY_400)
    img_preview_falla = ft.Image(src="", width=80, height=80, fit=ft.BoxFit.COVER, border_radius=8, visible=False)

    lbl_foto_ref = ft.Text("Sin foto de componente", size=12, color=ft.Colors.GREY_400)
    img_preview_ref = ft.Image(src="", width=80, height=80, fit=ft.BoxFit.COVER, border_radius=8, visible=False)

    lbl_foto_sop = ft.Text("Sin foto en este paso", size=12, color=ft.Colors.GREY_400)
    img_preview_sop = ft.Image(src="", width=75, height=75, fit=ft.BoxFit.COVER, border_radius=8, visible=False)

    def aplicar_imagen_capturada(destino: str, ruta: str, nombre_mostrar: str):
        estado_fotos[destino] = ruta
        if destino == "falla":
            lbl_foto_falla.value = f"Listo: {nombre_mostrar}"
            lbl_foto_falla.color = NEON_CYAN
            img_preview_falla.src = ruta
            img_preview_falla.visible = True
        elif destino == "refaccion":
            lbl_foto_ref.value = f"Listo: {nombre_mostrar}"
            lbl_foto_ref.color = NEON_AMBER
            img_preview_ref.src = ruta
            img_preview_ref.visible = True
        elif destino == "sop_paso":
            lbl_foto_sop.value = f"Foto paso: {nombre_mostrar}"
            lbl_foto_sop.color = NEON_PURPLE
            img_preview_sop.src = ruta
            img_preview_sop.visible = True
        page.update()
    async def abrir_camara_directa(destino: str):
        if not CAMARA_SOPORTADA:
            toast("Cámara no disponible en este equipo; usa Galería", NEON_AMBER)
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
                        aplicar_imagen_capturada(destino, ruta_temp, "Foto de Cámara")
                        toast("Foto capturada", NEON_GREEN)
                    cerrar_dialogo(None)
                except Exception as ex_cap:
                    toast(f"Error al capturar: {ex_cap}", NEON_RED)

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
                toast("En PC usa Galería; en celular abre Cámara", NEON_AMBER)
                return

            cam_trasera = next((c for c in camaras if "back" in str(c.lens_direction).lower()), camaras[0])
            await visor_camara.initialize(description=cam_trasera, resolution_preset=fc.ResolutionPreset.MEDIUM, enable_audio=False)
            page.update()
        except Exception:
            toast("Usa Galería en este dispositivo", NEON_AMBER)

    async def seleccionar_galeria(destino: str):
        picker = picker_falla if destino == "falla" else (picker_ref if destino == "refaccion" else picker_sop)
        archivos = await picker.pick_files(allow_multiple=False, file_type=ft.FilePickerFileType.IMAGE)
        if archivos:
            aplicar_imagen_capturada(destino, archivos[0].path, archivos[0].name)

    header_hud = ft.Container(
        padding=ft.Padding.only(left=16, right=16, top=14, bottom=12),
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT, colors=["#0F172A", "#1E293B"]),
        border=ft.Border.only(bottom=ft.BorderSide(1.5, NEON_CYAN)),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row([
                    ft.Icon(ft.Icons.PRECISION_MANUFACTURING, color=NEON_CYAN, size=26),
                    ft.Column([
                        ft.Text("MTTO BIELAS OS", size=17, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                        ft.Text("TELEMETRÍA, OEE & SOPs v3.0", size=10, color=NEON_CYAN, weight=ft.FontWeight.W_600),
                    ], spacing=0),
                ]),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                    border_radius=20,
                    bgcolor="#064E3B",
                    border=ft.Border.all(1, NEON_GREEN),
                    content=ft.Row([
                        ft.Icon(ft.Icons.CLOUD_DONE, color=NEON_GREEN, size=14),
                        ft.Text("ONLINE", size=11, color=NEON_GREEN, weight=ft.FontWeight.BOLD),
                    ], spacing=4),
                ),
            ],
        ),
    )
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
    dd_ref_usada = ft.Dropdown(
        label="Refacción instalada (Descuenta stock auto)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
        options=[ft.dropdown.Option("NINGUNA", "Ninguna (Solo ajuste/reparación)")],
        value="NINGUNA",
        expand=True,
    )
    in_cant_usada = ft.TextField(label="Cant.", value="0", width=80, keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    in_acciones = ft.TextField(label="Acciones correctivas realizadas", multiline=True, min_lines=2, border_color=BORDER_GLOW, focused_border_color=NEON_CYAN)
    in_tecnico = ft.TextField(label="Técnico responsable", border_color=BORDER_GLOW, focused_border_color=NEON_CYAN, prefix_icon=ft.Icons.ENGINEERING)
    prog_falla = ft.ProgressBar(visible=False, color=NEON_CYAN, bgcolor=CARD_BG)

    def enviar_reporte_falla(e):
        if not all([in_linea.value, in_desc.value, in_inicio.value, in_entrega.value, in_acciones.value, in_tecnico.value]):
            toast("Completa todos los campos obligatorios", NEON_AMBER)
            return
        try:
            t1 = datetime.strptime(in_inicio.value.strip(), "%H:%M")
            t2 = datetime.strptime(in_entrega.value.strip(), "%H:%M")
            if t2 < t1:
                toast("La hora de entrega debe ser mayor a inicio", NEON_AMBER)
                return
        except ValueError:
            toast("Formato de hora inválido. Usa HH:MM (ej. 14:30)", NEON_AMBER)
            return

        prog_falla.visible = True
        page.update()

        url_evidencia = ""
        if estado_fotos["falla"]:
            try:
                url_evidencia = subir_foto_supabase(estado_fotos["falla"], "falla")
            except Exception as ex:
                toast(f"Aviso foto: {ex}", NEON_AMBER)

        cod_sel = dd_ref_usada.value
        cant_sel = int(in_cant_usada.value or 0) if cod_sel != "NINGUNA" else 0
        texto_ref = "Ninguna"
        if cod_sel != "NINGUNA":
            for item in catalogo_cache:
                if item["codigo"] == cod_sel:
                    texto_ref = f"{item['codigo']} - {item['nombre']}"
                    break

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
            res = httpx.post(f"{REST_URL}/tiempos_muertos", json=payload, headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code in (200, 201):
                if cod_sel != "NINGUNA" and cant_sel > 0:
                    for item in catalogo_cache:
                        if item["codigo"] == cod_sel:
                            nuevo_stock = max(0, int(item.get("stock", 0)) - cant_sel)
                            httpx.patch(f"{REST_URL}/refacciones?codigo=eq.{cod_sel}", json={"stock": nuevo_stock}, headers=HEADERS, timeout=10, verify=certifi.where())
                            break
                minutos = int((t2 - t1).total_seconds() / 60)
                toast(f"TELEMETRÍA ENVIADA ({minutos} min muertos)", NEON_GREEN)
                in_linea.value = in_desc.value = in_inicio.value = in_entrega.value = in_acciones.value = in_tecnico.value = ""
                dd_tipo.value = "Mecánica"
                dd_ref_usada.value = "NINGUNA"
                in_cant_usada.value = "0"
                estado_fotos["falla"] = ""
                lbl_foto_falla.value = "Sin evidencia adjunta"
                lbl_foto_falla.color = ft.Colors.GREY_400
                img_preview_falla.visible = False
            else:
                toast(f"Error Supabase: {res.text}", NEON_RED)
        except Exception as ex:
            toast(f"Fallo de red: {ex}", NEON_RED)
        finally:
            prog_falla.visible = False
            page.update()
    vista_fallas = ft.Container(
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
                            ft.Row([
                                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=NEON_CYAN),
                                ft.Text("REGISTRO DE PARO Y EVIDENCIA", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN),
                            ]),
                            dd_turno,
                            in_linea,
                            dd_tipo,
                            in_desc,
                            ft.Row([in_inicio, in_entrega], spacing=10),
                            ft.Row([dd_ref_usada, in_cant_usada], spacing=10),
                            in_acciones,
                            in_tecnico,
                            ft.Container(
                                padding=10,
                                border_radius=10,
                                bgcolor="#0B1120",
                                border=ft.Border.all(1, NEON_CYAN),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Column([
                                            ft.Row([
                                                ft.Button("Cámara", icon=ft.Icons.CAMERA_ALT, bgcolor=NEON_CYAN, color=BG_DARK, on_click=lambda e: page.run_task(abrir_camara_directa, "falla")),
                                                ft.Button("Galería", icon=ft.Icons.PHOTO_LIBRARY, on_click=lambda e: page.run_task(seleccionar_galeria, "falla")),
                                            ], spacing=8),
                                            lbl_foto_falla,
                                        ], spacing=6, expand=True),
                                        img_preview_falla,
                                    ],
                                ),
                            ),
                            prog_falla,
                            ft.Button("TRANSMITIR REPORTE A BITÁCORA", icon=ft.Icons.CLOUD_UPLOAD, on_click=enviar_reporte_falla, bgcolor=NEON_CYAN, color=BG_DARK, height=48, width=400),
                        ],
                    ),
                )
            ],
        ),
    )
    txt_buscar = ft.TextField(
        label="Buscar refacción por código o palabra clave",
        prefix_icon=ft.Icons.SEARCH,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
        on_submit=lambda e: cargar_refacciones(txt_buscar.value),
        expand=True,
    )
    lista_refacciones = ft.Column(spacing=10)

    def cargar_refacciones(filtro=""):
        lista_refacciones.controls.clear()
        try:
            res = httpx.get(f"{REST_URL}/refacciones?select=*&order=nombre.asc", headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code != 200:
                toast(f"Error inventario ({res.status_code})", NEON_RED)
                return

            catalogo_cache.clear()
            catalogo_cache.extend(res.json())

            opciones_dd = [ft.dropdown.Option("NINGUNA", "Ninguna (Solo ajuste/reparación)")]
            for item in catalogo_cache:
                opciones_dd.append(ft.dropdown.Option(item["codigo"], f"{item['codigo']} - {item['nombre']} (Stock: {item.get('stock', 0)})"))
            dd_ref_usada.options = opciones_dd

            for item in catalogo_cache:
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

                    lista_refacciones.controls.append(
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
            toast(f"Error red catálogo: {ex}", NEON_RED)
        page.update()
    ref_cod = ft.TextField(label="Código (ej. VAL-015)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_nom = ft.TextField(label="Nombre del componente", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_cat = ft.TextField(label="Categoría", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_kw = ft.TextField(label="Palabras clave (coma)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_ubi = ft.TextField(label="Ubicación (ej. Gaveta B4)", border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)
    ref_stk = ft.TextField(label="Stock inicial", value="1", keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW, focused_border_color=NEON_AMBER)

    def abrir_modal_nueva_ref(e):
        def cerrar_ref_dlg(ev):
            dlg_nueva_ref.open = False
            page.update()

        def guardar_ref_click(ev):
            if not ref_cod.value or not ref_nom.value:
                toast("Código y Nombre son obligatorios", NEON_AMBER)
                return
            url_foto = ""
            if estado_fotos["refaccion"]:
                try:
                    url_foto = subir_foto_supabase(estado_fotos["refaccion"], "ref")
                except Exception as ex:
                    toast(f"Aviso foto: {ex}", NEON_AMBER)

            payload = {
                "codigo": ref_cod.value.strip().upper(),
                "nombre": ref_nom.value.strip(),
                "categoria": ref_cat.value.strip(),
                "palabras_clave": ref_kw.value.strip(),
                "ubicacion": ref_ubi.value.strip(),
                "stock": int(ref_stk.value or 0),
                "foto_url": url_foto,
            }
            res = httpx.post(f"{REST_URL}/refacciones", json=payload, headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code in (200, 201):
                toast("COMPONENTE GUARDADO", NEON_GREEN)
                ref_cod.value = ref_nom.value = ref_cat.value = ref_kw.value = ref_ubi.value = ""
                ref_stk.value = "1"
                estado_fotos["refaccion"] = ""
                lbl_foto_ref.value = "Sin foto de componente"
                img_preview_ref.visible = False
                cerrar_ref_dlg(None)
                cargar_refacciones(txt_buscar.value)
            else:
                toast(f"Error: {res.text}", NEON_RED)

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
                        ft.Row([
                            ft.Button("Cámara", icon=ft.Icons.PHOTO_CAMERA, bgcolor=NEON_AMBER, color=BG_DARK, on_click=lambda ev: page.run_task(abrir_camara_directa, "refaccion")),
                            ft.Button("Galería", icon=ft.Icons.PHOTO_LIBRARY, on_click=lambda ev: page.run_task(seleccionar_galeria, "refaccion")),
                        ]),
                        lbl_foto_ref,
                        img_preview_ref,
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

    vista_refacciones = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row([txt_buscar, ft.IconButton(icon=ft.Icons.SEARCH, icon_color=NEON_AMBER, on_click=lambda e: cargar_refacciones(txt_buscar.value))]),
                ft.Button("NUEVA REFACCIÓN EN ALMACÉN", icon=ft.Icons.ADD_CIRCLE, bgcolor=NEON_AMBER, color=BG_DARK, on_click=abrir_modal_nueva_ref, width=400),
                lista_refacciones,
            ],
        ),
    )
    lista_historial = ft.Column(spacing=10)

    def abrir_editor_reporte(reg: dict):
        ed_turno = ft.Dropdown(
            label="Turno",
            options=[
                ft.dropdown.Option("1ro Diurno (8.0h)"),
                ft.dropdown.Option("2do Vespertino (7.5h)"),
                ft.dropdown.Option("3ro Nocturno (8.5h)"),
            ],
            value=reg.get("turno") or "1ro Diurno (8.0h)",
        )
        ed_linea = ft.TextField(label="Línea / Máquina", value=reg.get("linea_maquina", ""))
        ed_tipo = ft.Dropdown(
            label="Tipo de Falla",
            options=[
                ft.dropdown.Option("Mecánica"),
                ft.dropdown.Option("Eléctrica"),
                ft.dropdown.Option("Neumática"),
                ft.dropdown.Option("Control / PLC"),
                ft.dropdown.Option("Operación / Ajuste"),
            ],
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
                    toast("Entrega debe ser mayor a inicio", NEON_AMBER)
                    return
            except ValueError:
                toast("Formato HH:MM inválido", NEON_AMBER)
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
            res = httpx.patch(f"{REST_URL}/tiempos_muertos?id=eq.{reg['id']}", json=payload_ed, headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code in (200, 204):
                toast("REPORTE ACTUALIZADO EN BITÁCORA", NEON_GREEN)
                cerrar_ed(None)
                cargar_historial()
            else:
                toast(f"Error al editar: {res.text}", NEON_RED)

        dlg_ed = ft.AlertDialog(
            modal=True,
            bgcolor=CARD_BG,
            title=ft.Text(f"EDITAR REPORTE #{reg['id']}", color=NEON_CYAN, weight=ft.FontWeight.BOLD, size=16),
            content=ft.Container(
                width=330,
                height=420,
                content=ft.Column(
                    scroll=ft.ScrollMode.ADAPTIVE,
                    spacing=8,
                    controls=[ed_turno, ed_linea, ed_tipo, ed_desc, ft.Row([ed_inicio, ed_entrega], spacing=8), ed_acciones, ed_tecnico],
                ),
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=cerrar_ed),
                ft.Button("Guardar Cambios", bgcolor=NEON_CYAN, color=BG_DARK, on_click=guardar_edicion),
            ],
        )
        page.overlay.append(dlg_ed)
        dlg_ed.open = True
        page.update()
    def cargar_historial():
        lista_historial.controls.clear()
        try:
            res = httpx.get(f"{REST_URL}/tiempos_muertos?select=*&order=id.desc&limit=20", headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code != 200:
                toast("No se pudo cargar la bitácora", NEON_RED)
                return

            for f in res.json():
                try:
                    t1 = datetime.strptime(f["hora_inicio"], "%H:%M")
                    t2 = datetime.strptime(f["hora_entrega"], "%H:%M")
                    mins = int((t2 - t1).total_seconds() / 60)
                except Exception:
                    mins = 0

                evidencia_url = f.get("foto_evidencia_url") or ""
                badge_foto = (
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                        border_radius=6,
                        bgcolor="#064E3B",
                        content=ft.Row([ft.Icon(ft.Icons.IMAGE, size=13, color=NEON_GREEN), ft.Text("CON FOTO", size=10, color=NEON_GREEN, weight=ft.FontWeight.BOLD)], spacing=4),
                    )
                    if evidencia_url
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
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(f"{f.get('fecha', '')} | {f.get('linea_maquina', '')}", weight=ft.FontWeight.BOLD, color=NEON_CYAN, size=14, expand=True),
                                        ft.IconButton(icon=ft.Icons.EDIT_NOTE, icon_color=NEON_AMBER, tooltip="Editar reporte", on_click=lambda e, reg=f: abrir_editor_reporte(reg)),
                                        ft.Container(padding=ft.Padding.symmetric(horizontal=8, vertical=2), border_radius=8, bgcolor="#4C0519", border=ft.Border.all(1, NEON_RED), content=ft.Text(f"{mins} MIN", size=11, weight=ft.FontWeight.BOLD, color=NEON_RED)),
                                    ],
                                ),
                                ft.Text(f"Turno: {f.get('turno', '1ro Diurno (8.0h)')}", size=11, color=NEON_PURPLE),
                                ft.Text(f"Falla ({f.get('tipo_falla', '')}): {f.get('descripcion_falla', '')}", size=13, color=ft.Colors.WHITE),
                                ft.Text(f"Acción: {f.get('acciones_tomadas', '')}", size=12, color=ft.Colors.GREY_300),
                                ft.Text(f"Refacción: {f.get('refaccion_usada', 'Ninguna')} (Cant: {f.get('cantidad_usada', 0)})", size=12, color=NEON_AMBER),
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(f"Técnico: {f.get('tecnico', '')} ({f.get('hora_inicio', '')}-{f.get('hora_entrega', '')})", size=11, color=ft.Colors.GREY_400),
                                        badge_foto,
                                    ],
                                ),
                            ],
                        ),
                    )
                )
        except Exception as ex:
            toast(f"Error historial: {ex}", NEON_RED)
        page.update()

    vista_historial = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("BITÁCORA EN VIVO (EDITABLE)", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN),
                        ft.IconButton(icon=ft.Icons.REFRESH, icon_color=NEON_CYAN, on_click=lambda e: cargar_historial()),
                    ],
                ),
                lista_historial,
            ],
        ),
    )
    dd_kpi_turno = ft.Dropdown(
        label="Calcular KPIs para Turno",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        options=[
            ft.dropdown.Option("TODOS", "Todos los Turnos (Promedio)"),
            ft.dropdown.Option("1ro Diurno (8.0h)", "1ro Diurno (8.0h)"),
            ft.dropdown.Option("2do Vespertino (7.5h)", "2do Vespertino (7.5h)"),
            ft.dropdown.Option("3ro Nocturno (8.5h)", "3ro Nocturno (8.5h)"),
        ],
        value="TODOS",
        on_select=lambda e: calcular_kpis_quincena(),
    )
    panel_kpis_contenido = ft.Column(spacing=10)

    def calcular_kpis_quincena():
        panel_kpis_contenido.controls.clear()
        try:
            fecha_limite = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
            url = f"{REST_URL}/tiempos_muertos?select=*&fecha=gte.{fecha_limite}&order=id.desc"
            res = httpx.get(url, headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code != 200:
                toast("Error al calcular KPIs", NEON_RED)
                return

            registros = res.json()
            turno_sel = dd_kpi_turno.value
            if turno_sel != "TODOS":
                registros = [r for r in registros if (r.get("turno") or "1ro Diurno (8.0h)") == turno_sel]

            total_tm = 0.0
            fallas_desc = []
            fallas_tipo = []
            maquinas = []

            for r in registros:
                try:
                    t1 = datetime.strptime(r["hora_inicio"], "%H:%M")
                    t2 = datetime.strptime(r["hora_entrega"], "%H:%M")
                    mins = max(0.0, (t2 - t1).total_seconds() / 60.0)
                    total_tm += mins
                except Exception:
                    pass
                fallas_desc.append(f"{r.get('linea_maquina', '')}: {r.get('descripcion_falla', '')}")
                fallas_tipo.append(r.get("tipo_falla", "General"))
                maquinas.append(r.get("linea_maquina", "Sin línea"))

            dias_quincena = 12
            min_por_turno = TURNOS_MINUTOS.get(turno_sel, 480.0) if turno_sel != "TODOS" else 480.0
            tiempo_planificado = min_por_turno * dias_quincena

            num_fallas = len(registros)
            disponibilidad = max(0.0, ((tiempo_planificado - total_tm) / tiempo_planificado) * 100.0)
            oee_val = disponibilidad * 0.90
            mttr = (total_tm / num_fallas) if num_fallas > 0 else 0.0
            mtbf = ((tiempo_planificado - total_tm) / num_fallas) if num_fallas > 0 else tiempo_planificado

            top_falla = Counter(fallas_desc).most_common(1)[0] if fallas_desc else ("Sin fallas registradas", 0)
            top_tipo = Counter(fallas_tipo).most_common(1)[0] if fallas_tipo else ("N/A", 0)
            top_maq = Counter(maquinas).most_common(1)[0] if maquinas else ("N/A", 0)
            def tarjeta_metrica(titulo: str, valor: str, sub: str, color: str):
                return ft.Container(
                    padding=12,
                    bgcolor=CARD_BG,
                    border_radius=12,
                    border=ft.Border.all(1, color),
                    expand=True,
                    content=ft.Column(
                        spacing=2,
                        controls=[
                            ft.Text(titulo, size=11, color=ft.Colors.GREY_400, weight=ft.FontWeight.BOLD),
                            ft.Text(valor, size=20, color=color, weight=ft.FontWeight.BOLD),
                            ft.Text(sub, size=10, color=ft.Colors.GREY_300),
                        ],
                    ),
                )

            panel_kpis_contenido.controls.extend([
                ft.Row([
                    tarjeta_metrica("OEE QUINCENAL", f"{oee_val:.1f}%", "Disp x 90% Rend/Cal", NEON_CYAN),
                    tarjeta_metrica("DISPONIBILIDAD", f"{disponibilidad:.1f}%", f"{int(total_tm)} min muertos", NEON_GREEN),
                ], spacing=10),
                ft.Row([
                    tarjeta_metrica("MTTR (REPARACIÓN)", f"{mttr:.1f} min", "Promedio por falla", NEON_AMBER),
                    tarjeta_metrica("MTBF (CONFIABILIDAD)", f"{mtbf:.0f} min", f"{num_fallas} paros en 14d", NEON_PURPLE),
                ], spacing=10),
                ft.Container(
                    padding=14,
                    bgcolor="#1F1226",
                    border_radius=12,
                    border=ft.Border.all(1.5, NEON_RED),
                    content=ft.Column(
                        spacing=6,
                        controls=[
                            ft.Row([ft.Icon(ft.Icons.REPEAT_ON, color=NEON_RED), ft.Text("FALLA MÁS REPETITIVA (CAMBIO DE TURNO 14D)", weight=ft.FontWeight.BOLD, size=12, color=NEON_RED)]),
                            ft.Text(f"Evento: {top_falla[0]} ({top_falla[1]} veces)", size=14, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                            ft.Text(f"Categoría crítica: {top_tipo[0]} ({top_tipo[1]} eventos)", size=12, color=NEON_AMBER),
                            ft.Text(f"Equipo con más paros: {top_maq[0]} ({top_maq[1]} paros)", size=12, color=NEON_CYAN),
                        ],
                    ),
                ),
            ])
        except Exception as ex:
            toast(f"Error KPIs: {ex}", NEON_RED)
        page.update()

    vista_kpis = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Text("INDICADORES DE SUPERVISIÓN (ÚLTIMOS 14 DÍAS)", weight=ft.FontWeight.BOLD, size=14, color=NEON_CYAN),
                dd_kpi_turno,
                panel_kpis_contenido,
            ],
        ),
    )
    txt_buscar_sop = ft.TextField(
        label="Buscar SOP por título, línea o máquina",
        prefix_icon=ft.Icons.MENU_BOOK,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_PURPLE,
        on_submit=lambda e: cargar_sops(txt_buscar_sop.value),
        expand=True,
    )
    lista_sops = ft.Column(spacing=10)

    def abrir_detalle_sop(sop: dict):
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
                ft.Button("VER VIDEO DEMOSTRACIÓN (30-45 MIN)", icon=ft.Icons.PLAY_CIRCLE_FILL, bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda e, url=video_link: page.launch_url(url), width=320)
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

    def cargar_sops(filtro=""):
        lista_sops.controls.clear()
        try:
            res = httpx.get(f"{REST_URL}/instrucciones_trabajo?select=*&order=id.desc", headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code != 200:
                toast("Error al cargar instrucciones", NEON_RED)
                return
            for s in res.json():
                busq = f"{s.get('titulo', '')} {s.get('linea', '')} {s.get('maquina', '')}".lower()
                if filtro.lower() in busq:
                    lista_sops.controls.append(
                        ft.Container(
                            padding=12,
                            bgcolor=CARD_BG,
                            border_radius=12,
                            border=ft.Border.all(1, NEON_PURPLE),
                            on_click=lambda e, item=s: abrir_detalle_sop(item),
                            content=ft.Column(
                                spacing=4,
                                controls=[
                                    ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text(s.get("titulo", ""), weight=ft.FontWeight.BOLD, color=NEON_PURPLE, size=15, expand=True), ft.Icon(ft.Icons.ARROW_FORWARD_IOS, size=14, color=NEON_CYAN)]),
                                    ft.Text(f"Línea: {s.get('linea', '')} | Máquina: {s.get('maquina', '')}", size=12, color=NEON_CYAN),
                                    ft.Text(f"EPP: {s.get('epp', '')}", size=11, color=NEON_AMBER),
                                    ft.Text(f"Elaboró: {s.get('elaboro', '')} | VoBo: {s.get('vobo', '')}", size=11, color=ft.Colors.GREY_400),
                                ],
                            ),
                        )
                    )
        except Exception as ex:
            toast(f"Error SOPs: {ex}", NEON_RED)
        page.update()
    def solicitar_nip_sop(e):
        in_nip = ft.TextField(label="NIP de Supervisor", password=True, can_reveal_password=True, keyboard_type=ft.KeyboardType.NUMBER)

        def cerrar_nip(ev):
            dlg_nip.open = False
            page.update()

        def validar_nip(ev):
            if in_nip.value == NIP_SUPERVISOR:
                cerrar_nip(None)
                abrir_creador_sop()
            else:
                toast("NIP INCORRECTO - ACCESO DENEGADO", NEON_RED)

        dlg_nip = ft.AlertDialog(
            modal=True,
            bgcolor=CARD_BG,
            title=ft.Row([ft.Icon(ft.Icons.LOCK, color=NEON_PURPLE), ft.Text("ACCESO SUPERVISOR", color=NEON_PURPLE, weight=ft.FontWeight.BOLD, size=16)]),
            content=in_nip,
            actions=[ft.TextButton("Cancelar", on_click=cerrar_nip), ft.Button("Desbloquear", bgcolor=NEON_PURPLE, color=BG_DARK, on_click=validar_nip)],
        )
        page.overlay.append(dlg_nip)
        dlg_nip.open = True
        page.update()

    def abrir_creador_sop():
        pasos_sop_temp.clear()
        sop_titulo = ft.TextField(label="Título de la Instrucción")
        sop_linea = ft.TextField(label="Línea")
        sop_maq = ft.TextField(label="Máquina")
        sop_epp = ft.TextField(label="EPP Requerido (ej. Guantes, Lentes)")
        sop_video = ft.TextField(label="Enlace Video Demostración (YouTube / Drive)")
        sop_elaboro = ft.TextField(label="Elaboró (Nombre)")
        sop_vobo = ft.TextField(label="VoBo (Autorizó)")
        in_paso_txt = ft.TextField(label="Descripción del paso a agregar", multiline=True)
        col_pasos_agregados = ft.Column(spacing=4)

        def agregar_paso_lista(ev):
            if not in_paso_txt.value:
                toast("Escribe la instrucción del paso", NEON_AMBER)
                return
            url_p = ""
            if estado_fotos["sop_paso"]:
                try:
                    url_p = subir_foto_supabase(estado_fotos["sop_paso"], "sop")
                except Exception as ex:
                    toast(f"Aviso foto paso: {ex}", NEON_AMBER)
            num = len(pasos_sop_temp) + 1
            pasos_sop_temp.append({"texto": in_paso_txt.value.strip(), "foto_url": url_p})
            col_pasos_agregados.controls.append(ft.Text(f"Paso {num}: {in_paso_txt.value.strip()} {'[Con Foto]' if url_p else ''}", size=11, color=NEON_GREEN))
            in_paso_txt.value = ""
            estado_fotos["sop_paso"] = ""
            lbl_foto_sop.value = "Sin foto en este paso"
            img_preview_sop.visible = False
            page.update()

        def cerrar_creador(ev):
            dlg_crear_sop.open = False
            page.update()

        def publicar_sop(ev):
            if not all([sop_titulo.value, sop_linea.value, sop_maq.value, sop_epp.value, sop_elaboro.value, sop_vobo.value]) or not pasos_sop_temp:
                toast("Completa los encabezados y agrega al menos 1 paso", NEON_AMBER)
                return
            payload_sop = {
                "titulo": sop_titulo.value.strip(),
                "linea": sop_linea.value.strip(),
                "maquina": sop_maq.value.strip(),
                "epp": sop_epp.value.strip(),
                "pasos_json": pasos_sop_temp,
                "video_url": (sop_video.value or "").strip(),
                "elaboro": sop_elaboro.value.strip(),
                "vobo": sop_vobo.value.strip(),
            }
            res = httpx.post(f"{REST_URL}/instrucciones_trabajo", json=payload_sop, headers=HEADERS, timeout=15, verify=certifi.where())
            if res.status_code in (200, 201):
                toast("INSTRUCCIÓN PUBLICADA PARA TÉCNICOS", NEON_GREEN)
                cerrar_creador(None)
                cargar_sops()
            else:
                toast(f"Error al guardar SOP: {res.text}", NEON_RED)

        dlg_crear_sop = ft.AlertDialog(
            modal=True,
            bgcolor=CARD_BG,
            title=ft.Text("CREAR INSTRUCCIÓN DE TRABAJO", color=NEON_PURPLE, weight=ft.FontWeight.BOLD, size=15),
            content=ft.Container(
                width=340,
                height=460,
                content=ft.Column(
                    scroll=ft.ScrollMode.ADAPTIVE,
                    spacing=8,
                    controls=[
                        sop_titulo, sop_linea, sop_maq, sop_epp, sop_video, sop_elaboro, sop_vobo,
                        ft.Divider(color=NEON_PURPLE),
                        ft.Text("PASOS ENUMERADOS CON EVIDENCIA", size=12, weight=ft.FontWeight.BOLD, color=NEON_PURPLE),
                        in_paso_txt,
                        ft.Row([
                            ft.Button("Cámara", icon=ft.Icons.CAMERA_ALT, on_click=lambda ev: page.run_task(abrir_camara_directa, "sop_paso")),
                            ft.Button("Galería", icon=ft.Icons.PHOTO_LIBRARY, on_click=lambda ev: page.run_task(seleccionar_galeria, "sop_paso")),
                        ]),
                        lbl_foto_sop,
                        img_preview_sop,
                        ft.Button("+ Agregar Paso a la Lista", icon=ft.Icons.ADD, on_click=agregar_paso_lista, width=320),
                        col_pasos_agregados,
                    ],
                ),
            ),
            actions=[ft.TextButton("Cancelar", on_click=cerrar_creador), ft.Button("Publicar SOP", bgcolor=NEON_PURPLE, color=BG_DARK, on_click=publicar_sop)],
        )
        page.overlay.append(dlg_crear_sop)
        dlg_crear_sop.open = True
        page.update()

    vista_sops = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row([txt_buscar_sop, ft.IconButton(icon=ft.Icons.SEARCH, icon_color=NEON_PURPLE, on_click=lambda e: cargar_sops(txt_buscar_sop.value))]),
                ft.Button("CREAR INSTRUCCIÓN (SOLO SUPERVISOR)", icon=ft.Icons.LOCK_OUTLINE, bgcolor=NEON_PURPLE, color=BG_DARK, on_click=solicitar_nip_sop, width=400),
                lista_sops,
            ],
        ),
    )
    contenedor_principal = ft.Container(content=vista_fallas)

    def cambiar_pestana(e):
        idx = e.control.selected_index
        if idx == 0:
            contenedor_principal.content = vista_fallas
            cargar_refacciones()
        elif idx == 1:
            contenedor_principal.content = vista_refacciones
            cargar_refacciones(txt_buscar.value)
        elif idx == 2:
            contenedor_principal.content = vista_historial
            cargar_historial()
        elif idx == 3:
            contenedor_principal.content = vista_kpis
            calcular_kpis_quincena()
        elif idx == 4:
            contenedor_principal.content = vista_sops
            cargar_sops(txt_buscar_sop.value)
        page.update()

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#0B1120",
        indicator_color="#1E293B",
        selected_index=0,
        on_change=cambiar_pestana,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.BOLT, label="Reportar"),
            ft.NavigationBarDestination(icon=ft.Icons.INVENTORY, label="Almacén"),
            ft.NavigationBarDestination(icon=ft.Icons.EDIT_DOCUMENT, label="Bitácora"),
            ft.NavigationBarDestination(icon=ft.Icons.ANALYTICS, label="KPIs/OEE"),
            ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK, label="SOPs"),
        ],
    )

    page.add(
        ft.Column(
            spacing=0,
            controls=[header_hud, contenedor_principal],
        )
    )
    cargar_refacciones()

ft.run(main)
