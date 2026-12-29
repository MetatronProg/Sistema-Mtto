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

    # En estado_fotos (Bloque 2), agrega "faltante": ""
    estado_fotos = {"falla": "", "refaccion": "", "sop_paso": "", "faltante": ""}

    lbl_foto_falt = ft.Text("Sin foto de placa/pieza", size=12, color=ft.Colors.GREY_400)
    img_preview_falt = ft.Image(src="", width=75, height=75, fit=ft.BoxFit.COVER, border_radius=8, visible=False)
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
        elif destino == "faltante":
            lbl_foto_falt.value = f"Foto: {nombre_mostrar}"
            lbl_foto_falt.color = NEON_RED
            img_preview_falt.src = ruta
            img_preview_falt.visible = True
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

    lista_alertas_almacen = ft.Column(spacing=8)

    def cargar_alertas_almacen():
        lista_alertas_almacen.controls.clear()
        try:
            res = httpx.get(
                f"{REST_URL}/solicitudes_refacciones?select=*&estatus=neq.SURTIDA&order=id.desc",
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
            if res.status_code == 200:
                datos = res.json()
                for a in datos:
                    es_obs = "Obsoleta" in a.get("motivo", "")
                    col_tag = NEON_PURPLE if es_obs else NEON_RED

                    def marcar_surtida(ev, id_alerta=a["id"]):
                        httpx.patch(
                            f"{REST_URL}/solicitudes_refacciones?id=eq.{id_alerta}",
                            json={"estatus": "SURTIDA"},
                            headers=HEADERS,
                            timeout=10,
                            verify=certifi.where(),
                        )
                        toast("REEMPLAZO MARCADO COMO SURTIDO", NEON_GREEN)
                        cargar_alertas_almacen()

                    lista_alertas_almacen.controls.append(
                        ft.Container(
                            padding=10,
                            bgcolor="#1A1025" if es_obs else "#231018",
                            border_radius=10,
                            border=ft.Border.all(1, col_tag),
                            content=ft.Column(
                                spacing=3,
                                controls=[
                                    ft.Row(
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                        controls=[
                                            ft.Text(f"[{a.get('especialidad','')}] {a.get('motivo','').upper()}", size=11, weight=ft.FontWeight.BOLD, color=col_tag),
                                            ft.Text(a.get("fecha", ""), size=11, color=ft.Colors.GREY_400),
                                        ],
                                    ),
                                    ft.Text(f"{a.get('tipo_refaccion','')} - {a.get('descripcion','')}", weight=ft.FontWeight.BOLD, size=13, color=ft.Colors.WHITE),
                                    ft.Text(f"No. Parte: {a.get('numero_parte','N/A')} | Modelo: {a.get('numero_modelo','N/A')}", size=12, color=NEON_AMBER),
                                    ft.Row(
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                        controls=[
                                            ft.Text(f"Pidió: {a.get('tecnico','')} ({a.get('linea_maquina','')})", size=11, color=ft.Colors.GREY_300),
                                            ft.TextButton("Marcar Surtida", on_click=marcar_surtida),
                                        ],
                                    ),
                                ],
                            ),
                        )
                    )
        except Exception:
            pass
        page.update()

    def abrir_modal_faltante(e):
        dd_esp = ft.Dropdown(
            label="Área / Especialidad",
            options=[ft.dropdown.Option("Eléctrico"), ft.dropdown.Option("Mecánico")],
            value="Eléctrico",
        )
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
                toast("Llena Tipo, N° Parte, N° Modelo y Técnico", NEON_AMBER)
                return

            url_f = ""
            if estado_fotos["faltante"]:
                try:
                    url_f = subir_foto_supabase(estado_fotos["faltante"], "faltante")
                except Exception as ex:
                    toast(f"Aviso foto: {ex}", NEON_AMBER)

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
            res = httpx.post(f"{REST_URL}/solicitudes_refacciones", json=payload_f, headers=HEADERS, timeout=12, verify=certifi.where())
            if res.status_code in (200, 201):
                toast("AVISO DE FALTANTE / REEMPLAZO ENVIADO", NEON_GREEN)
                estado_fotos["faltante"] = ""
                lbl_foto_falt.value = "Sin foto de placa/pieza"
                img_preview_falt.visible = False
                cerrar_falt(None)
                cargar_alertas_almacen()
            else:
                toast(f"Error: {res.text}", NEON_RED)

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
                    controls=[
                        dd_esp,
                        dd_motivo,
                        in_tipo_ref,
                        in_num_parte,
                        in_num_modelo,
                        in_desc_falt,
                        in_maq_falt,
                        in_tec_falt,
                        ft.Row([
                            ft.Button("Cámara (Placa)", icon=ft.Icons.CAMERA_ALT, bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda ev: page.run_task(abrir_camara_directa, "faltante")),
                            ft.Button("Galería", icon=ft.Icons.PHOTO_LIBRARY, on_click=lambda ev: page.run_task(seleccionar_galeria, "faltante")),
                        ]),
                        lbl_foto_falt,
                        img_preview_falt,
                    ],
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

    vista_refacciones = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row([txt_buscar, ft.IconButton(icon=ft.Icons.SEARCH, icon_color=NEON_AMBER, on_click=lambda e: cargar_refacciones(txt_buscar.value))]),
                ft.Row(
                    [
                        ft.Button("+ Alta Refacción", icon=ft.Icons.ADD_CIRCLE, bgcolor=NEON_AMBER, color=BG_DARK, on_click=abrir_modal_nueva_ref, expand=True),
                        ft.Button("Faltante / Obsoleta", icon=ft.Icons.REPORT_PROBLEM, bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=abrir_modal_faltante, expand=True),
                    ],
                    spacing=8,
                ),
                ft.Text("ALERTAS DE FALTANTES Y REEMPLAZOS ACTIVOS", size=12, weight=ft.FontWeight.BOLD, color=NEON_RED),
                lista_alertas_almacen,
                ft.Divider(color=BORDER_GLOW),
                ft.Text("INVENTARIO DISPONIBLE EN ALMACÉN", size=12, weight=ft.FontWeight.BOLD, color=NEON_AMBER),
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
        # ==========================================
    # PESTAÑA 6: VACACIONES, SALDOS Y COBERTURAS
    # ==========================================
    dias_vac_seleccionados = []
    tecnicos_cache = []
    saldo_actual_tecnico = {"dias": 12, "aniversario": "N/A"}

    def calcular_dias_lft_mexico(fecha_ing_str: str) -> tuple[int, str]:
        """Calcula días de vacaciones según LFT México y próximo aniversario."""
        try:
            f_ing = datetime.strptime(fecha_ing_str.strip(), "%Y-%m-%d").date()
            hoy = datetime.now().date()
            anios = hoy.year - f_ing.year - ((hoy.month, hoy.day) < (f_ing.month, f_ing.day))
            anios_calculo = max(1, anios)
            if anios_calculo == 1:
                dias = 12
            elif anios_calculo == 2:
                dias = 14
            elif anios_calculo == 3:
                dias = 16
            elif anios_calculo == 4:
                dias = 18
            elif anios_calculo == 5:
                dias = 20
            else:
                dias = 20 + ((anios_calculo - 5) // 5 + 1) * 2

            prox_aniv = f_ing.replace(year=hoy.year if (f_ing.month, f_ing.day) >= (hoy.month, hoy.day) else hoy.year + 1)
            return dias, prox_aniv.strftime("%Y-%m-%d")
        except Exception:
            return 12, "Fecha inválida"

    dd_vac_tecnico = ft.Dropdown(
        label="Seleccionar Técnico registrado (o Nuevo abajo)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_GREEN,
        options=[ft.dropdown.Option("NUEVO", "+ Registrarme por primera vez")],
        value="NUEVO",
    )
    in_vac_nombre = ft.TextField(label="Nombre completo del Técnico", border_color=BORDER_GLOW, focused_border_color=NEON_GREEN)
    in_vac_nomina = ft.TextField(label="No. Nómina", expand=True, border_color=BORDER_GLOW, focused_border_color=NEON_GREEN)
    in_vac_tel = ft.TextField(label="WhatsApp (10 dígitos)", keyboard_type=ft.KeyboardType.PHONE, expand=True, border_color=BORDER_GLOW, focused_border_color=NEON_GREEN)
    in_vac_ingreso = ft.TextField(label="Fecha Ingreso (YYYY-MM-DD)", hint_text="2024-05-15", expand=True, border_color=BORDER_GLOW, focused_border_color=NEON_GREEN)
    in_vac_saldo = ft.TextField(label="Días Disponibles", value="12", width=120, keyboard_type=ft.KeyboardType.NUMBER, border_color=BORDER_GLOW, focused_border_color=NEON_GREEN)
    dd_vac_turno = ft.Dropdown(
        label="Turno",
        border_color=BORDER_GLOW,
        options=[
            ft.dropdown.Option("1ro Diurno (8.0h)"),
            ft.dropdown.Option("2do Vespertino (7.5h)"),
            ft.dropdown.Option("3ro Nocturno (8.5h)"),
        ],
        value="1ro Diurno (8.0h)",
    )

    lbl_info_saldo = ft.Text("Saldo: 12 días disponibles | Próximo aniversario: N/A", size=12, color=NEON_CYAN, weight=ft.FontWeight.BOLD)

    def actualizar_preview_saldo(e=None):
        if in_vac_ingreso.value and len(in_vac_ingreso.value.strip()) == 10:
            dias_ley, prox = calcular_dias_lft_mexico(in_vac_ingreso.value)
            if dd_vac_tecnico.value == "NUEVO":
                in_vac_saldo.value = str(dias_ley)
            saldo_num = int(in_vac_saldo.value or 0)
            saldo_actual_tecnico["dias"] = saldo_num
            saldo_actual_tecnico["aniversario"] = prox
            lbl_info_saldo.value = f"Saldo: {saldo_num} días | Por ley ({dias_ley}d) - Próx. aniversario: {prox}"
            lbl_info_saldo.color = NEON_GREEN if saldo_num > 0 else NEON_RED
        page.update()

    in_vac_ingreso.on_change = actualizar_preview_saldo
    in_vac_saldo.on_change = actualizar_preview_saldo

    def al_elegir_tecnico_vac(e):
        sel = dd_vac_tecnico.value
        if sel == "NUEVO":
            in_vac_nombre.value = in_vac_nomina.value = in_vac_tel.value = in_vac_ingreso.value = ""
            in_vac_saldo.value = "12"
            lbl_info_saldo.value = "Ingresa tu fecha de ingreso para calcular tus días por ley"
        else:
            for t in tecnicos_cache:
                if t["nombre"] == sel:
                    in_vac_nombre.value = t.get("nombre", "")
                    in_vac_nomina.value = t.get("nomina", "")
                    in_vac_tel.value = t.get("telefono", "")
                    in_vac_ingreso.value = t.get("fecha_ingreso") or ""
                    in_vac_saldo.value = str(t.get("dias_disponibles", 12))
                    dd_vac_turno.value = t.get("turno") or "1ro Diurno (8.0h)"
                    actualizar_preview_saldo()
                    break
        refrescar_chips_dias()
        page.update()

    dd_vac_tecnico.on_select = al_elegir_tecnico_vac
    col_chips_dias = ft.Row(wrap=True, spacing=6)
    lbl_total_dias = ft.Text("Días seleccionados: 0", size=12, color=NEON_AMBER, weight=ft.FontWeight.BOLD)

    def refrescar_chips_dias():
        dias_vac_seleccionados.sort()
        col_chips_dias.controls.clear()
        for d in dias_vac_seleccionados:
            col_chips_dias.controls.append(
                ft.Chip(
                    label=ft.Text(d, size=11, color=ft.Colors.WHITE),
                    bgcolor="#1E293B",
                    on_delete=lambda e, fecha_del=d: quitar_dia_vac(fecha_del),
                )
            )
        cant_pedida = len(dias_vac_seleccionados)
        disp = int(in_vac_saldo.value or 0)
        restante = disp - cant_pedida
        if cant_pedida == 0:
            lbl_total_dias.value = "Días seleccionados: 0"
            lbl_total_dias.color = NEON_AMBER
        elif restante < 0:
            lbl_total_dias.value = f"Seleccionados: {cant_pedida}d | QUEDARÁS CON {abs(restante)} DÍA(S) EN CONTRA (Requiere criterio Admin)"
            lbl_total_dias.color = NEON_RED
        else:
            lbl_total_dias.value = f"Seleccionados: {cant_pedida}d | Te quedarían {restante} días disponibles"
            lbl_total_dias.color = NEON_GREEN
        page.update()

    def quitar_dia_vac(fecha_str: str):
        if fecha_str in dias_vac_seleccionados:
            dias_vac_seleccionados.remove(fecha_str)
            refrescar_chips_dias()

    def agregar_dia_suelto(e):
        if e.control.value:
            f_str = e.control.value.strftime("%Y-%m-%d")
            if f_str not in dias_vac_seleccionados:
                dias_vac_seleccionados.append(f_str)
                refrescar_chips_dias()

    def agregar_rango_semana(e):
        if e.control.start_value and e.control.end_value:
            actual = e.control.start_value
            fin = e.control.end_value
            while actual <= fin:
                f_str = actual.strftime("%Y-%m-%d")
                if f_str not in dias_vac_seleccionados:
                    dias_vac_seleccionados.append(f_str)
                actual += timedelta(days=1)
            refrescar_chips_dias()

    dp_dia_suelto = ft.DatePicker(on_change=agregar_dia_suelto)
    dp_rango_semana = ft.DateRangePicker(on_change=agregar_rango_semana)
    page.overlay.extend([dp_dia_suelto, dp_rango_semana])

    def abrir_selector_dia(e):
        dp_dia_suelto.open = True
        page.update()

    def abrir_selector_rango(e):
        dp_rango_semana.open = True
        page.update()

    def enviar_solicitud_vacaciones(e):
        nombre = in_vac_nombre.value.strip()
        nomina = in_vac_nomina.value.strip()
        tel = in_vac_tel.value.strip()
        f_ing = in_vac_ingreso.value.strip()
        turno = dd_vac_turno.value
        saldo_disp = int(in_vac_saldo.value or 0)

        if not nombre or not tel or not dias_vac_seleccionados:
            toast("Llena tu nombre, WhatsApp y elige al menos 1 día", NEON_AMBER)
            return

        # 1. Guardar o actualizar técnico en el directorio de Supabase
        payload_tec = {
            "nombre": nombre,
            "nomina": nomina,
            "turno": turno,
            "telefono": tel,
            "dias_disponibles": saldo_disp,
        }
        if len(f_ing) == 10:
            payload_tec["fecha_ingreso"] = f_ing

        httpx.post(
            f"{REST_URL}/tecnicos_dir?on_conflict=nombre",
            json=payload_tec,
            headers={**HEADERS, "Prefer": "resolution=merge-duplicates"},
            timeout=10,
            verify=certifi.where(),
        )

        # 2. Revisar disponibilidad contra solicitudes APROBADAS o PENDIENTES
        res_exist = httpx.get(f"{REST_URL}/vacaciones?select=*&estatus=neq.RECHAZADA", headers=HEADERS, timeout=12, verify=certifi.where())
        conflictos = []
        if res_exist.status_code == 200:
            for reg in res_exist.json():
                if reg.get("tecnico_nombre") == nombre:
                    continue
                dias_ocupados = reg.get("dias_solicitados") or []
                empalme = set(dias_vac_seleccionados).intersection(set(dias_ocupados))
                if empalme:
                    conflictos.append(f"{reg['tecnico_nombre']} ({', '.join(sorted(empalme))})")

        if conflictos:
            toast(f"DÍAS OCUPADOS POR: {' | '.join(conflictos)}", NEON_RED)
            return

        # 3. Calcular si lleva días en contra y enviar solicitud
        cant_pedida = len(dias_vac_seleccionados)
        en_contra = max(0, cant_pedida - saldo_disp)

        payload_vac = {
            "tecnico_nombre": nombre,
            "nomina": nomina,
            "turno": turno,
            "telefono": tel,
            "dias_solicitados": list(dias_vac_seleccionados),
            "total_dias": cant_pedida,
            "dias_en_contra": en_contra,
            "estatus": "PENDIENTE",
        }
        res_post = httpx.post(f"{REST_URL}/vacaciones", json=payload_vac, headers=HEADERS, timeout=12, verify=certifi.where())
        if res_post.status_code in (200, 201):
            msg_extra = f" (Con {en_contra}d en contra)" if en_contra > 0 else ""
            toast(f"SOLICITUD ENVIADA AL SUPERVISOR{msg_extra}", NEON_GREEN)
            dias_vac_seleccionados.clear()
            refrescar_chips_dias()
            cargar_datos_vacaciones()
        else:
            toast(f"Error al solicitar: {res_post.text}", NEON_RED)
    lista_solicitudes_vac = ft.Column(spacing=10)

    def abrir_autorizador_admin(sol: dict):
        in_nip_vac = ft.TextField(label="NIP de Supervisor", password=True, can_reveal_password=True, keyboard_type=ft.KeyboardType.NUMBER)
        opciones_cubre = [ft.dropdown.Option(t["nombre"], f"{t['nombre']} ({t.get('turno','')})") for t in tecnicos_cache if t["nombre"] != sol["tecnico_nombre"]]
        opciones_cubre.insert(0, ft.dropdown.Option("Sin asignar", "Sin asignar cobertura"))

        dd_cubre = ft.Dropdown(label="Técnico asignado para cubrir", options=opciones_cubre, value="Sin asignar")
        in_nota_admin = ft.TextField(label="Nota / Acuerdo de cobertura", hint_text="Ej. Cubre guardia 1er turno")

        def cerrar_aut(e):
            dlg_aut.open = False
            page.update()

        def procesar_decision(nuevo_estatus: str):
            if in_nip_vac.value != NIP_SUPERVISOR:
                toast("NIP DE ADMINISTRADOR INCORRECTO", NEON_RED)
                return

            cubre_nombre = dd_cubre.value
            nota = in_nota_admin.value.strip()

            # Actualizar estatus en Supabase
            res_patch = httpx.patch(
                f"{REST_URL}/vacaciones?id=eq.{sol['id']}",
                json={"estatus": nuevo_estatus, "tecnico_cubre": cubre_nombre, "nota_admin": nota},
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
            if res_patch.status_code in (200, 204):
                # Si se AUTORIZA, descontar los días del saldo del técnico (permite saldo negativo / en contra)
                if nuevo_estatus == "AUTORIZADA":
                    for t in tecnicos_cache:
                        if t["nombre"] == sol["tecnico_nombre"]:
                            saldo_prev = int(t.get("dias_disponibles", 12))
                            nuevo_saldo = saldo_prev - int(sol.get("total_dias", 0))
                            httpx.patch(
                                f"{REST_URL}/tecnicos_dir?nombre=eq.{sol['tecnico_nombre']}",
                                json={"dias_disponibles": nuevo_saldo},
                                headers=HEADERS,
                                timeout=10,
                                verify=certifi.where(),
                            )
                            break

                toast(f"SOLICITUD {nuevo_estatus}", NEON_GREEN if nuevo_estatus == "AUTORIZADA" else NEON_RED)
                cerrar_aut(None)
                cargar_datos_vacaciones()

                # Preparar mensaje de WhatsApp directo al técnico solicitante
                tel_limpio = "".join(filter(str.isdigit, str(sol.get("telefono", ""))))
                if len(tel_limpio) == 10:
                    tel_limpio = f"52{tel_limpio}"
                dias_txt = ", ".join(sol.get("dias_solicitados") or [])
                msg_wa = (
                    f"Hola {sol['tecnico_nombre']}, tus vacaciones ({dias_txt}) han sido *{nuevo_estatus}*. "
                    f"Cubre tus días: *{cubre_nombre}*. {nota}"
                )
                if tel_limpio:
                    page.launch_url(f"https://wa.me{tel_limpio}?text={msg_wa.replace(' ', '%20')}")
            else:
                toast(f"Error: {res_patch.text}", NEON_RED)

        alerta_contra = (
            ft.Text(f"⚠️ ALERTA: Esta solicitud deja {sol.get('dias_en_contra', 0)} día(s) EN CONTRA.", color=NEON_RED, weight=ft.FontWeight.BOLD, size=12)
            if int(sol.get("dias_en_contra", 0)) > 0
            else ft.Text("Saldo suficiente para cubrir estos días.", color=NEON_GREEN, size=12)
        )

        dlg_aut = ft.AlertDialog(
            modal=True,
            bgcolor=CARD_BG,
            title=ft.Text(f"GESTIONAR VACACIONES - {sol['tecnico_nombre']}", color=NEON_GREEN, weight=ft.FontWeight.BOLD, size=15),
            content=ft.Container(
                width=330,
                height=340,
                content=ft.Column(
                    scroll=ft.ScrollMode.ADAPTIVE,
                    spacing=8,
                    controls=[
                        ft.Text(f"Días pedidos ({sol['total_dias']}): {', '.join(sol.get('dias_solicitados') or [])}", size=12, color=ft.Colors.WHITE),
                        alerta_contra,
                        dd_cubre,
                        in_nota_admin,
                        in_nip_vac,
                    ],
                ),
            ),
            actions=[
                ft.TextButton("Cerrar", on_click=cerrar_aut),
                ft.Button("Rechazar", bgcolor=NEON_RED, color=ft.Colors.WHITE, on_click=lambda e: procesar_decision("RECHAZADA")),
                ft.Button("Autorizar y Avisar", bgcolor=NEON_GREEN, color=BG_DARK, on_click=lambda e: procesar_decision("AUTORIZADA")),
            ],
        )
        page.overlay.append(dlg_aut)
        dlg_aut.open = True
        page.update()
    def cargar_datos_vacaciones():
        lista_solicitudes_vac.controls.clear()
        try:
            # 1. Cargar directorio de técnicos
            res_t = httpx.get(f"{REST_URL}/tecnicos_dir?select=*&order=nombre.asc", headers=HEADERS, timeout=10, verify=certifi.where())
            if res_t.status_code == 200:
                tecnicos_cache.clear()
                tecnicos_cache.extend(res_t.json())
                opts = [ft.dropdown.Option("NUEVO", "+ Registrarme por primera vez")]
                for t in tecnicos_cache:
                    opts.append(ft.dropdown.Option(t["nombre"], f"{t['nombre']} (Saldo: {t.get('dias_disponibles', 12)}d)"))
                dd_vac_tecnico.options = opts

            # 2. Cargar historial de solicitudes
            res_v = httpx.get(f"{REST_URL}/vacaciones?select=*&order=id.desc&limit=25", headers=HEADERS, timeout=12, verify=certifi.where())
            if res_v.status_code == 200:
                for s in res_v.json():
                    est = s.get("estatus", "PENDIENTE")
                    col_est = NEON_GREEN if est == "AUTORIZADA" else (NEON_RED if est == "RECHAZADA" else NEON_AMBER)
                    en_contra = int(s.get("dias_en_contra", 0))

                    lista_solicitudes_vac.controls.append(
                        ft.Container(
                            padding=12,
                            bgcolor=CARD_BG,
                            border_radius=12,
                            border=ft.Border.all(1, col_est),
                            content=ft.Column(
                                spacing=4,
                                controls=[
                                    ft.Row(
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                        controls=[
                                            ft.Text(f"{s.get('tecnico_nombre', '')} ({s.get('turno', '')})", weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, size=14, expand=True),
                                            ft.Container(
                                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                                border_radius=8,
                                                bgcolor="#0B1120",
                                                border=ft.Border.all(1, col_est),
                                                content=ft.Text(est, size=10, weight=ft.FontWeight.BOLD, color=col_est),
                                            ),
                                        ],
                                    ),
                                    ft.Text(f"Días ({s.get('total_dias', 0)}): {', '.join(s.get('dias_solicitados') or [])}", size=12, color=NEON_CYAN),
                                    ft.Text(f"⚠️ Días en contra solicitados: {en_contra}", size=11, color=NEON_RED) if en_contra > 0 else ft.Container(),
                                    ft.Text(f"Cubre: {s.get('tecnico_cubre', 'Sin asignar')} | Nota: {s.get('nota_admin', '')}", size=12, color=NEON_AMBER),
                                    ft.Row(
                                        alignment=ft.MainAxisAlignment.END,
                                        controls=[
                                            ft.Button("Gestionar (Admin)", icon=ft.Icons.ADMIN_PANEL_SETTINGS, on_click=lambda e, item=s: abrir_autorizador_admin(item), height=34),
                                        ],
                                    ),
                                ],
                            ),
                        )
                    )
        except Exception as ex:
            toast(f"Error vacaciones: {ex}", NEON_RED)
        page.update()

    vista_vacaciones = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Container(
                    padding=10,
                    bgcolor="#1E1B4B",
                    border_radius=10,
                    border=ft.Border.all(1, NEON_AMBER),
                    content=ft.Row([
                        ft.Icon(ft.Icons.INFO_OUTLINE, color=NEON_AMBER),
                        ft.Text("Tomar una semana como mínimo para agendar días de vacaciones.", color=NEON_AMBER, weight=ft.FontWeight.BOLD, size=12, expand=True),
                    ]),
                ),
                ft.Container(
                    padding=14,
                    bgcolor=CARD_BG,
                    border_radius=14,
                    border=ft.Border.all(1, BORDER_GLOW),
                    content=ft.Column(
                        spacing=10,
                        controls=[
                            ft.Text("SOLICITUD Y SALDO DE VACACIONES", weight=ft.FontWeight.BOLD, size=14, color=NEON_GREEN),
                            dd_vac_tecnico,
                            in_vac_nombre,
                            ft.Row([in_vac_nomina, in_vac_tel], spacing=8),
                            ft.Row([in_vac_ingreso, in_vac_saldo], spacing=8),
                            dd_vac_turno,
                            lbl_info_saldo,
                            ft.Row(
                                [
                                    ft.Button(
                                        "+ Día Suelto",
                                        icon=ft.Icons.TODAY,
                                        on_click=abrir_selector_dia,
                                        expand=True,
                                    ),
                                    ft.Button(
                                        "+ Semana / Rango",
                                        icon=ft.Icons.DATE_RANGE,
                                        bgcolor=NEON_CYAN,
                                        color=BG_DARK,
                                        on_click=abrir_selector_rango,
                                        expand=True,
                                    ),
                                ],
                                spacing=8,
                            ),
                            col_chips_dias,
                            lbl_total_dias,
                            ft.Button("VERIFICAR DISPONIBILIDAD Y SOLICITAR", icon=ft.Icons.SEND, bgcolor=NEON_GREEN, color=BG_DARK, on_click=enviar_solicitud_vacaciones, height=46, width=400),
                        ],
                    ),
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("CALENDARIO Y SOLICITUDES DEL EQUIPO", weight=ft.FontWeight.BOLD, size=13, color=NEON_CYAN),
                        ft.IconButton(icon=ft.Icons.REFRESH, icon_color=NEON_CYAN, on_click=lambda e: cargar_datos_vacaciones()),
                    ],
                ),
                lista_solicitudes_vac,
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
        elif idx == 5:
            contenedor_principal.content = vista_vacaciones
            cargar_datos_vacaciones()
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
            ft.NavigationBarDestination(icon=ft.Icons.BEACH_ACCESS, label="Vacaciones"),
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
