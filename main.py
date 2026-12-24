import os
import time
import tempfile
import flet as ft
import httpx
import certifi
from datetime import datetime

try:
    import flet_camera as fc
    CAMARA_SOPORTADA = True
except ImportError:
    fc = None
    CAMARA_SOPORTADA = False

# ==========================================
# CREDENCIALES DE SUPABASE (MTTO BIELAS OS)
# ==========================================
SUPABASE_URL = "https://whbevavpzioiosbiputd.supabase.co"
REST_URL = f"{SUPABASE_URL}/rest/v1"
STORAGE_URL = f"{SUPABASE_URL}/storage/v1/object/evidencias"
SUPABASE_KEY = "sb_publishable_h8yuMiOkpJhScsca2t-wdQ_rbfiBvZz"

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

BG_DARK = "#090D16"
CARD_BG = "#111827"
NEON_CYAN = "#00F0FF"
NEON_AMBER = "#FFB800"
NEON_GREEN = "#00E676"
NEON_RED = "#FF3D71"
BORDER_GLOW = "#1E293B"

def subir_foto_supabase(ruta_local: str, prefijo: str) -> str:
    if not ruta_local or not os.path.exists(ruta_local):
        return ""
    ext = os.path.splitext(ruta_local)[1].lower() or ".jpg"
    nombre_archivo = f"{prefijo}_{int(time.time())}{ext}"
    mime = "image/png" if ext == ".png" else "image/jpeg"

    headers_upload = {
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
        headers=headers_upload,
        timeout=25,
        verify=certifi.where(),
    )
    if res.status_code in (200, 201):
        return f"{SUPABASE_URL}/storage/v1/object/public/evidencias/{nombre_archivo}"
    raise Exception(f"Storage ({res.status_code}): {res.text}")

async def main(page: ft.Page):
    page.title = "MTTO BIELAS OS // HUD"
    page.bgcolor = BG_DARK
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.scroll = ft.ScrollMode.ADAPTIVE

    estado_fotos = {"falla": "", "refaccion": ""}
    catalogo_cache = []

    def toast(texto: str, color: str = NEON_GREEN):
        sb = ft.SnackBar(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.BOLT, color=BG_DARK),
                    ft.Text(
                        texto,
                        color=BG_DARK,
                        weight=ft.FontWeight.BOLD,
                        expand=True,
                    ),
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

    lbl_foto_falla = ft.Text(
        "Sin evidencia adjunta", size=12, color=ft.Colors.GREY_400
    )
    img_preview_falla = ft.Image(
        src="",
        width=85,
        height=85,
        fit=ft.BoxFit.COVER,
        border_radius=8,
        visible=False,
    )

    lbl_foto_ref = ft.Text(
        "Sin foto de componente", size=12, color=ft.Colors.GREY_400
    )
    img_preview_ref = ft.Image(
        src="",
        width=85,
        height=85,
        fit=ft.BoxFit.COVER,
        border_radius=8,
        visible=False,
    )

    def aplicar_imagen_capturada(destino: str, ruta: str, nombre_mostrar: str):
        estado_fotos[destino] = ruta
        if destino == "falla":
            lbl_foto_falla.value = f"Listo: {nombre_mostrar}"
            lbl_foto_falla.color = NEON_CYAN
            img_preview_falla.src = ruta
            img_preview_falla.visible = True
        else:
            lbl_foto_ref.value = f"Listo: {nombre_mostrar}"
            lbl_foto_ref.color = NEON_AMBER
            img_preview_ref.src = ruta
            img_preview_ref.visible = True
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
                        ruta_temp = os.path.join(
                            tempfile.gettempdir(),
                            f"captura_{destino}_{int(time.time())}.jpg",
                        )
                        with open(ruta_temp, "wb") as f_img:
                            f_img.write(img_bytes)
                        aplicar_imagen_capturada(
                            destino, ruta_temp, "Foto de Cámara"
                        )
                        toast("Foto capturada correctamente", NEON_GREEN)
                    cerrar_dialogo(None)
                except Exception as ex_cap:
                    toast(f"Error al capturar: {ex_cap}", NEON_RED)

            dlg_cam = ft.AlertDialog(
                modal=True,
                bgcolor=CARD_BG,
                title=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            "CÁMARA DE EVIDENCIA",
                            size=15,
                            weight=ft.FontWeight.BOLD,
                            color=NEON_CYAN,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CLOSE,
                            icon_color=NEON_RED,
                            on_click=cerrar_dialogo,
                        ),
                    ],
                ),
                content=ft.Container(
                    width=320,
                    height=380,
                    border_radius=12,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    content=visor_camara,
                ),
                actions=[
                    ft.Button(
                        "CAPTURAR FOTO",
                        icon=ft.Icons.CAMERA,
                        bgcolor=NEON_CYAN,
                        color=BG_DARK,
                        on_click=tomar_foto_click,
                        width=300,
                        height=45,
                    )
                ],
                actions_alignment=ft.MainAxisAlignment.CENTER,
            )
            page.overlay.append(dlg_cam)
            dlg_cam.open = True
            page.update()

            camaras = await visor_camara.get_available_cameras()
            if not camaras:
                cerrar_dialogo(None)
                toast(
                    "En Windows usa Galería (Cámara es para Android)",
                    NEON_AMBER,
                )
                return

            cam_trasera = next(
                (c for c in camaras if "back" in str(c.lens_direction).lower()),
                camaras[0],
            )
            await visor_camara.initialize(
                description=cam_trasera,
                resolution_preset=fc.ResolutionPreset.MEDIUM,
                enable_audio=False,
            )
            page.update()
        except Exception:
            toast(
                "En PC usa Galería; en el celular abrirá la Cámara", NEON_AMBER
            )

    async def seleccionar_galeria(destino: str):
        picker = picker_falla if destino == "falla" else picker_ref
        archivos = await picker.pick_files(
            allow_multiple=False,
            file_type=ft.FilePickerFileType.IMAGE,
        )
        if archivos:
            aplicar_imagen_capturada(destino, archivos[0].path, archivos[0].name)

    header_hud = ft.Container(
        padding=ft.Padding.only(left=16, right=16, top=14, bottom=12),
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#0F172A", "#1E293B"],
        ),
        border=ft.Border.only(bottom=ft.BorderSide(1.5, NEON_CYAN)),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.PRECISION_MANUFACTURING,
                            color=NEON_CYAN,
                            size=26,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    "MTTO BIELAS OS",
                                    size=17,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.Colors.WHITE,
                                ),
                                ft.Text(
                                    "TELEMETRÍA & BITÁCORA EN VIVO",
                                    size=10,
                                    color=NEON_CYAN,
                                    weight=ft.FontWeight.W_600,
                                ),
                            ],
                            spacing=0,
                        ),
                    ]
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                    border_radius=20,
                    bgcolor="#064E3B",
                    border=ft.Border.all(1, NEON_GREEN),
                    content=ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.CLOUD_DONE, color=NEON_GREEN, size=14
                            ),
                            ft.Text(
                                "ONLINE",
                                size=11,
                                color=NEON_GREEN,
                                weight=ft.FontWeight.BOLD,
                            ),
                        ],
                        spacing=4,
                    ),
                ),
            ],
        ),
    )
    # ==========================================
    # PESTAÑA 1: TELEMETRÍA DE FALLAS Y CONSUMOS
    # ==========================================
    in_linea = ft.TextField(
        label="Línea / Máquina (ej. Línea 1 - Prensa)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        prefix_icon=ft.Icons.MEMORY,
    )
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
    in_desc = ft.TextField(
        label="Descripción de la falla / Pieza dañada retirada",
        multiline=True,
        min_lines=2,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
    )
    in_inicio = ft.TextField(
        label="Inicio (HH:MM)",
        hint_text="08:15",
        expand=True,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        prefix_icon=ft.Icons.ACCESS_TIME,
    )
    in_entrega = ft.TextField(
        label="Entrega (HH:MM)",
        hint_text="09:00",
        expand=True,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        prefix_icon=ft.Icons.CHECK_CIRCLE_OUTLINE,
    )
    dd_ref_usada = ft.Dropdown(
        label="Refacción instalada (Descuenta stock auto)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
        options=[
            ft.dropdown.Option("NINGUNA", "Ninguna (Solo ajuste/reparación)")
        ],
        value="NINGUNA",
        expand=True,
    )
    in_cant_usada = ft.TextField(
        label="Cant.",
        value="0",
        width=80,
        keyboard_type=ft.KeyboardType.NUMBER,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    in_acciones = ft.TextField(
        label="Acciones correctivas realizadas",
        multiline=True,
        min_lines=2,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
    )
    in_tecnico = ft.TextField(
        label="Técnico responsable",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_CYAN,
        prefix_icon=ft.Icons.ENGINEERING,
    )
    prog_falla = ft.ProgressBar(visible=False, color=NEON_CYAN, bgcolor=CARD_BG)

    def enviar_reporte_falla(e):
        if not all(
            [
                in_linea.value,
                in_desc.value,
                in_inicio.value,
                in_entrega.value,
                in_acciones.value,
                in_tecnico.value,
            ]
        ):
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
                url_evidencia = subir_foto_supabase(
                    estado_fotos["falla"], "falla"
                )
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
            res = httpx.post(
                f"{REST_URL}/tiempos_muertos",
                json=payload,
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
            if res.status_code in (200, 201):
                if cod_sel != "NINGUNA" and cant_sel > 0:
                    for item in catalogo_cache:
                        if item["codigo"] == cod_sel:
                            nuevo_stock = max(
                                0, int(item.get("stock", 0)) - cant_sel
                            )
                            httpx.patch(
                                f"{REST_URL}/refacciones?codigo=eq.{cod_sel}",
                                json={"stock": nuevo_stock},
                                headers=HEADERS,
                                timeout=10,
                                verify=certifi.where(),
                            )
                            break

                minutos = int((t2 - t1).total_seconds() / 60)
                toast(f"TELEMETRÍA ENVIADA ({minutos} min muertos)", NEON_GREEN)

                in_linea.value = ""
                dd_tipo.value = "Mecánica"
                in_desc.value = ""
                in_inicio.value = ""
                in_entrega.value = ""
                dd_ref_usada.value = "NINGUNA"
                in_cant_usada.value = "0"
                in_acciones.value = ""
                in_tecnico.value = ""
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
                            ft.Row(
                                [
                                    ft.Icon(
                                        ft.Icons.WARNING_AMBER_ROUNDED,
                                        color=NEON_CYAN,
                                    ),
                                    ft.Text(
                                        "REGISTRO DE PARO Y EVIDENCIA",
                                        weight=ft.FontWeight.BOLD,
                                        size=14,
                                        color=NEON_CYAN,
                                    ),
                                ]
                            ),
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
                                        ft.Column(
                                            [
                                                ft.Row(
                                                    [
                                                        ft.Button(
                                                            "Cámara",
                                                            icon=ft.Icons.CAMERA_ALT,
                                                            bgcolor=NEON_CYAN,
                                                            color=BG_DARK,
                                                            on_click=lambda e: page.run_task(
                                                                abrir_camara_directa,
                                                                "falla",
                                                            ),
                                                        ),
                                                        ft.Button(
                                                            "Galería",
                                                            icon=ft.Icons.PHOTO_LIBRARY,
                                                            on_click=lambda e: page.run_task(
                                                                seleccionar_galeria,
                                                                "falla",
                                                            ),
                                                        ),
                                                    ],
                                                    spacing=8,
                                                ),
                                                lbl_foto_falla,
                                            ],
                                            spacing=6,
                                            expand=True,
                                        ),
                                        img_preview_falla,
                                    ],
                                ),
                            ),
                            prog_falla,
                            ft.Button(
                                "TRANSMITIR REPORTE A BITÁCORA",
                                icon=ft.Icons.CLOUD_UPLOAD,
                                on_click=enviar_reporte_falla,
                                bgcolor=NEON_CYAN,
                                color=BG_DARK,
                                height=48,
                                width=400,
                            ),
                        ],
                    ),
                )
            ],
        ),
    )
    # ==========================================
    # PESTAÑA 2: ALMACÉN VISUAL & BUSCADOR
    # ==========================================
    txt_buscar = ft.TextField(
        label="Filtrar por código, nombre o palabra clave",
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
            res = httpx.get(
                f"{REST_URL}/refacciones?select=*&order=nombre.asc",
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
            if res.status_code != 200:
                toast(f"Error al leer inventario ({res.status_code})", NEON_RED)
                return

            catalogo_cache.clear()
            catalogo_cache.extend(res.json())

            opciones_dd = [
                ft.dropdown.Option("NINGUNA", "Ninguna (Solo ajuste/reparación)")
            ]
            for item in catalogo_cache:
                opciones_dd.append(
                    ft.dropdown.Option(
                        item["codigo"],
                        f"{item['codigo']} - {item['nombre']} (Stock: {item.get('stock', 0)})",
                    )
                )
            dd_ref_usada.options = opciones_dd

            for item in catalogo_cache:
                texto_busq = f"{item.get('codigo', '')} {item.get('nombre', '')} {item.get('palabras_clave', '')} {item.get('categoria', '')}".lower()
                if filtro.lower() in texto_busq:
                    stock_num = int(item.get("stock", 0))
                    color_stock = (
                        NEON_GREEN
                        if stock_num > 2
                        else (NEON_AMBER if stock_num > 0 else NEON_RED)
                    )
                    foto_url = item.get("foto_url") or ""

                    img_widget = (
                        ft.Image(
                            src=foto_url,
                            width=72,
                            height=72,
                            fit=ft.BoxFit.COVER,
                            border_radius=10,
                        )
                        if foto_url
                        else ft.Container(
                            width=72,
                            height=72,
                            border_radius=10,
                            bgcolor="#0B1120",
                            border=ft.Border.all(1, BORDER_GLOW),
                            content=ft.Icon(
                                ft.Icons.INVENTORY_2_OUTLINED,
                                color=ft.Colors.GREY_600,
                                size=30,
                            ),
                        )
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
                                                    ft.Text(
                                                        item["codigo"],
                                                        weight=ft.FontWeight.BOLD,
                                                        color=NEON_AMBER,
                                                        size=13,
                                                    ),
                                                    ft.Container(
                                                        padding=ft.Padding.symmetric(
                                                            horizontal=8,
                                                            vertical=2,
                                                        ),
                                                        border_radius=8,
                                                        bgcolor="#0B1120",
                                                        border=ft.Border.all(
                                                            1, color_stock
                                                        ),
                                                        content=ft.Text(
                                                            f"STOCK: {stock_num}",
                                                            size=11,
                                                            weight=ft.FontWeight.BOLD,
                                                            color=color_stock,
                                                        ),
                                                    ),
                                                ],
                                            ),
                                            ft.Text(
                                                item["nombre"],
                                                weight=ft.FontWeight.BOLD,
                                                size=15,
                                                color=ft.Colors.WHITE,
                                            ),
                                            ft.Text(
                                                f"Ubicación: {item.get('ubicacion', 'N/A')} | Cat: {item.get('categoria', 'General')}",
                                                size=12,
                                                color=NEON_CYAN,
                                            ),
                                            ft.Text(
                                                f"Claves: {item.get('palabras_clave', '')}",
                                                size=11,
                                                color=ft.Colors.GREY_400,
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        )
                    )
        except Exception as ex:
            toast(f"Error red catálogo: {ex}", NEON_RED)
        page.update()

    vista_refacciones = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Row(
                    [
                        txt_buscar,
                        ft.IconButton(
                            icon=ft.Icons.SEARCH,
                            icon_color=NEON_AMBER,
                            on_click=lambda e: cargar_refacciones(
                                txt_buscar.value
                            ),
                        ),
                    ]
                ),
                lista_refacciones,
            ],
        ),
    )
    # ==========================================
    # PESTAÑA 3: ALTA DE NUEVA REFACCIÓN + FOTO
    # ==========================================
    ref_cod = ft.TextField(
        label="Código de parte (ej. VAL-015)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    ref_nom = ft.TextField(
        label="Nombre del componente",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    ref_cat = ft.TextField(
        label="Categoría (Neumática, Sensores, Control...)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    ref_kw = ft.TextField(
        label="Palabras clave (separadas por coma)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    ref_ubi = ft.TextField(
        label="Ubicación exacta (ej. Gaveta B4)",
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    ref_stk = ft.TextField(
        label="Stock inicial",
        value="1",
        keyboard_type=ft.KeyboardType.NUMBER,
        border_color=BORDER_GLOW,
        focused_border_color=NEON_AMBER,
    )
    prog_ref = ft.ProgressBar(visible=False, color=NEON_AMBER, bgcolor=CARD_BG)

    def guardar_refaccion(e):
        if not ref_cod.value or not ref_nom.value:
            toast("Código y Nombre son obligatorios", NEON_AMBER)
            return
        try:
            stock_val = int(ref_stk.value or 0)
        except ValueError:
            toast("El stock debe ser un número entero", NEON_AMBER)
            return

        prog_ref.visible = True
        page.update()

        url_foto = ""
        if estado_fotos["refaccion"]:
            try:
                url_foto = subir_foto_supabase(
                    estado_fotos["refaccion"], "ref"
                )
            except Exception as ex:
                toast(f"Aviso foto: {ex}", NEON_AMBER)

        payload = {
            "codigo": ref_cod.value.strip().upper(),
            "nombre": ref_nom.value.strip(),
            "categoria": ref_cat.value.strip(),
            "palabras_clave": ref_kw.value.strip(),
            "ubicacion": ref_ubi.value.strip(),
            "stock": stock_val,
            "foto_url": url_foto,
        }
        try:
            res = httpx.post(
                f"{REST_URL}/refacciones",
                json=payload,
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
            if res.status_code in (200, 201):
                toast("COMPONENTE REGISTRADO EN ALMACÉN", NEON_GREEN)
                ref_cod.value = ""
                ref_nom.value = ""
                ref_cat.value = ""
                ref_kw.value = ""
                ref_ubi.value = ""
                ref_stk.value = "1"
                estado_fotos["refaccion"] = ""
                lbl_foto_ref.value = "Sin foto de componente"
                lbl_foto_ref.color = ft.Colors.GREY_400
                img_preview_ref.visible = False
                cargar_refacciones()
            else:
                toast(f"Error: {res.text}", NEON_RED)
        except Exception as ex:
            toast(f"Error red: {ex}", NEON_RED)
        finally:
            prog_ref.visible = False
            page.update()

    vista_alta_ref = ft.Container(
        padding=14,
        content=ft.Column(
            spacing=10,
            controls=[
                ft.Container(
                    padding=14,
                    bgcolor=CARD_BG,
                    border_radius=14,
                    border=ft.Border.all(1, BORDER_GLOW),
                    content=ft.Column(
                        spacing=10,
                        controls=[
                            ft.Row(
                                [
                                    ft.Icon(
                                        ft.Icons.ADD_CIRCLE_OUTLINE,
                                        color=NEON_AMBER,
                                    ),
                                    ft.Text(
                                        "ALTA DE COMPONENTE EN ALMACÉN",
                                        weight=ft.FontWeight.BOLD,
                                        size=14,
                                        color=NEON_AMBER,
                                    ),
                                ]
                            ),
                            ref_cod,
                            ref_nom,
                            ref_cat,
                            ref_kw,
                            ref_ubi,
                            ref_stk,
                            ft.Container(
                                padding=10,
                                border_radius=10,
                                bgcolor="#0B1120",
                                border=ft.Border.all(1, NEON_AMBER),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Column(
                                            [
                                                ft.Row(
                                                    [
                                                        ft.Button(
                                                            "Cámara",
                                                            icon=ft.Icons.PHOTO_CAMERA,
                                                            bgcolor=NEON_AMBER,
                                                            color=BG_DARK,
                                                            on_click=lambda e: page.run_task(
                                                                abrir_camara_directa,
                                                                "refaccion",
                                                            ),
                                                        ),
                                                        ft.Button(
                                                            "Galería",
                                                            icon=ft.Icons.PHOTO_LIBRARY,
                                                            on_click=lambda e: page.run_task(
                                                                seleccionar_galeria,
                                                                "refaccion",
                                                            ),
                                                        ),
                                                    ],
                                                    spacing=8,
                                                ),
                                                lbl_foto_ref,
                                            ],
                                            spacing=6,
                                            expand=True,
                                        ),
                                        img_preview_ref,
                                    ],
                                ),
                            ),
                            prog_ref,
                            ft.Button(
                                "GUARDAR EN INVENTARIO NUBE",
                                icon=ft.Icons.SAVE,
                                on_click=guardar_refaccion,
                                bgcolor=NEON_AMBER,
                                color=BG_DARK,
                                height=48,
                                width=400,
                            ),
                        ],
                    ),
                )
            ],
        ),
    )
    # ==========================================
    # PESTAÑA 4: BITÁCORA EN VIVO (ÚLTIMAS FALLAS)
    # ==========================================
    lista_historial = ft.Column(spacing=10)

    def cargar_historial():
        lista_historial.controls.clear()
        try:
            res = httpx.get(
                f"{REST_URL}/tiempos_muertos?select=*&order=id.desc&limit=15",
                headers=HEADERS,
                timeout=12,
                verify=certifi.where(),
            )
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
                        content=ft.Row(
                            [
                                ft.Icon(
                                    ft.Icons.IMAGE, size=13, color=NEON_GREEN
                                ),
                                ft.Text(
                                    "CON EVIDENCIA FOTOGRÁFICA",
                                    size=10,
                                    color=NEON_GREEN,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ],
                            spacing=4,
                        ),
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
                                        ft.Text(
                                            f"{f.get('fecha', '')} | {f.get('linea_maquina', '')}",
                                            weight=ft.FontWeight.BOLD,
                                            color=NEON_CYAN,
                                            size=14,
                                        ),
                                        ft.Container(
                                            padding=ft.Padding.symmetric(
                                                horizontal=8, vertical=2
                                            ),
                                            border_radius=8,
                                            bgcolor="#4C0519",
                                            border=ft.Border.all(1, NEON_RED),
                                            content=ft.Text(
                                                f"{mins} MIN PARO",
                                                size=11,
                                                weight=ft.FontWeight.BOLD,
                                                color=NEON_RED,
                                            ),
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    f"Falla ({f.get('tipo_falla', '')}): {f.get('descripcion_falla', '')}",
                                    size=13,
                                    color=ft.Colors.WHITE,
                                ),
                                ft.Text(
                                    f"Acción: {f.get('acciones_tomadas', '')}",
                                    size=12,
                                    color=ft.Colors.GREY_300,
                                ),
                                ft.Text(
                                    f"Refacción usada: {f.get('refaccion_usada', 'Ninguna')} (Cant: {f.get('cantidad_usada', 0)})",
                                    size=12,
                                    color=NEON_AMBER,
                                ),
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(
                                            f"Técnico: {f.get('tecnico', '')} ({f.get('hora_inicio', '')} - {f.get('hora_entrega', '')})",
                                            size=11,
                                            color=ft.Colors.GREY_400,
                                        ),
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
                        ft.Text(
                            "BITÁCORA EN VIVO (ÚLTIMOS 15)",
                            weight=ft.FontWeight.BOLD,
                            size=14,
                            color=NEON_CYAN,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            icon_color=NEON_CYAN,
                            on_click=lambda e: cargar_historial(),
                        ),
                    ],
                ),
                lista_historial,
            ],
        ),
    )
    # ==========================================
    # NAVEGACIÓN PRINCIPAL HUD
    # ==========================================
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
            contenedor_principal.content = vista_alta_ref
        elif idx == 3:
            contenedor_principal.content = vista_historial
            cargar_historial()
        page.update()

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#0B1120",
        indicator_color="#1E293B",
        selected_index=0,
        on_change=cambiar_pestana,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.BOLT, label="Reportar"),
            ft.NavigationBarDestination(
                icon=ft.Icons.INVENTORY, label="Almacén"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.ADD_BOX, label="Alta Ref."
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.HISTORY, label="Bitácora"
            ),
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
