import flet as ft
import httpx
import certifi
from datetime import datetime

# ==========================================
# CREDENCIALES DE SUPABASE (MTTO BIELAS)
# ==========================================
SUPABASE_URL = "https://whbevavpzioiosbiputd.supabase.co/rest/v1/"
SUPABASE_KEY = "sb_publishable_h8yuMiOkpJhScsca2t-wdQ_rbfiBvZz"

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}


def main(page: ft.Page):
    page.title = "Mtto Bielas - Control"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 12
    page.scroll = ft.ScrollMode.ADAPTIVE

    def mostrar_mensaje(texto, color=ft.Colors.GREEN_700):
        page.snack_bar = ft.SnackBar(
            ft.Text(texto, color=ft.Colors.WHITE), bgcolor=color
        )
        page.snack_bar.open = True
        page.update()

    # ==========================================
    # PESTAÑA 1: CATÁLOGO DE REFACCIONES
    # ==========================================
    txt_buscar = ft.TextField(
        label="Buscar refacción o palabra clave",
        prefix_icon=ft.Icons.SEARCH,
        on_submit=lambda e: cargar_refacciones(txt_buscar.value),
    )
    lista_refacciones = ft.Column(spacing=8)

    def cargar_refacciones(filtro=""):
        lista_refacciones.controls.clear()
        try:
            url = f"{SUPABASE_URL}/refacciones?select=*&order=nombre.asc"
            res = httpx.get(
                url, headers=HEADERS, timeout=10, verify=certifi.where()
            )
            if res.status_code != 200:
                mostrar_mensaje(
                    f"Error Supabase ({res.status_code}): Revisa tu API Key",
                    ft.Colors.RED_700,
                )
                page.update()
                return

            datos = res.json()
            for item in datos:
                texto_busqueda = f"{item.get('codigo', '')} {item.get('nombre', '')} {item.get('palabras_clave', '')}".lower()
                if filtro.lower() in texto_busqueda:
                    lista_refacciones.controls.append(
                        ft.Card(
                            content=ft.Container(
                                padding=10,
                                content=ft.Column(
                                    [
                                        ft.Text(
                                            f"{item['codigo']} - {item['nombre']}",
                                            weight=ft.FontWeight.BOLD,
                                            size=15,
                                        ),
                                        ft.Text(
                                            f"Ubicación: {item.get('ubicacion', 'N/A')} | Stock: {item.get('stock', 0)}",
                                            size=13,
                                            color=ft.Colors.AMBER_300,
                                        ),
                                        ft.Text(
                                            f"Claves: {item.get('palabras_clave', '')}",
                                            size=12,
                                            color=ft.Colors.GREY_400,
                                        ),
                                    ],
                                    spacing=3,
                                ),
                            )
                        )
                    )
        except Exception as ex:
            mostrar_mensaje(
                f"Error al cargar refacciones: {ex}", ft.Colors.RED_700
            )
        page.update()

    vista_refacciones = ft.Column(
        [
            ft.Row(
                [
                    ft.Container(content=txt_buscar, expand=True),
                    ft.IconButton(
                        icon=ft.Icons.SEARCH,
                        on_click=lambda e: cargar_refacciones(txt_buscar.value),
                    ),
                ]
            ),
            lista_refacciones,
        ]
    )
    # ==========================================
    # PESTAÑA 2: REPORTAR TIEMPO MUERTO
    # ==========================================
    in_linea = ft.TextField(label="Línea / Máquina (ej. Línea 1 - Prensa)")
    dd_tipo = ft.Dropdown(
        label="Tipo de Falla",
        options=[
            ft.dropdown.Option("Mecánica"),
            ft.dropdown.Option("Eléctrica"),
            ft.dropdown.Option("Neumática"),
            ft.dropdown.Option("Control"),
            ft.dropdown.Option("Operación"),
        ],
        value="Mecánica",
    )
    in_desc = ft.TextField(
        label="Descripción de la falla", multiline=True, min_lines=2
    )
    in_inicio = ft.TextField(label="Hora Inicio (HH:MM ej. 08:15)", width=165)
    in_entrega = ft.TextField(label="Hora Entrega (HH:MM ej. 09:00)", width=165)
    in_acciones = ft.TextField(
        label="Acciones tomadas", multiline=True, min_lines=2
    )
    in_tecnico = ft.TextField(label="Nombre del Técnico")

    def guardar_falla(e):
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
            mostrar_mensaje(
                "Llena todos los campos obligatorios", ft.Colors.ORANGE_700
            )
            return
        try:
            t1 = datetime.strptime(in_inicio.value.strip(), "%H:%M")
            t2 = datetime.strptime(in_entrega.value.strip(), "%H:%M")
            if t2 < t1:
                mostrar_mensaje(
                    "La hora de entrega debe ser mayor a la de inicio",
                    ft.Colors.ORANGE_700,
                )
                return
        except ValueError:
            mostrar_mensaje(
                "Usa formato 24h HH:MM (ej. 14:30)", ft.Colors.ORANGE_700
            )
            return

        payload = {
            "fecha": datetime.now().strftime("%Y-%m-%d"),
            "linea_maquina": in_linea.value.strip(),
            "tipo_falla": dd_tipo.value,
            "descripcion_falla": in_desc.value.strip(),
            "hora_inicio": in_inicio.value.strip(),
            "hora_entrega": in_entrega.value.strip(),
            "acciones_tomadas": in_acciones.value.strip(),
            "tecnico": in_tecnico.value.strip(),
        }
        try:
            res = httpx.post(
                f"{SUPABASE_URL}/tiempos_muertos",
                json=payload,
                headers=HEADERS,
                timeout=10,
                verify=certifi.where(),
            )
            if res.status_code in (200, 201):
                minutos = int((t2 - t1).total_seconds() / 60)
                mostrar_mensaje(
                    f"Falla enviada a la nube ({minutos} min muertos)"
                )
                in_linea.value = ""
                in_desc.value = ""
                in_inicio.value = ""
                in_entrega.value = ""
                in_acciones.value = ""
                page.update()
            else:
                mostrar_mensaje(
                    f"Error Supabase: {res.text}", ft.Colors.RED_700
                )
        except Exception as ex:
            mostrar_mensaje(f"Sin conexión: {ex}", ft.Colors.RED_700)

    vista_fallas = ft.Column(
        [
            ft.Text(
                "Reporte de Tiempo Muerto", size=18, weight=ft.FontWeight.BOLD
            ),
            in_linea,
            dd_tipo,
            in_desc,
            ft.Row(
                [in_inicio, in_entrega],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            in_acciones,
            in_tecnico,
            ft.ElevatedButton(
                "Enviar Reporte a Bitácora",
                icon=ft.Icons.CLOUD_UPLOAD,
                on_click=guardar_falla,
                width=350,
            ),
        ],
        spacing=10,
    )
    # ==========================================
    # PESTAÑA 3: ALTA DE REFACCIÓN
    # ==========================================
    ref_cod = ft.TextField(label="Código (ej. VAL-010)")
    ref_nom = ft.TextField(label="Nombre del componente")
    ref_cat = ft.TextField(label="Categoría (Neumática, Eléctrica, etc.)")
    ref_kw = ft.TextField(label="Palabras clave (separadas por coma)")
    ref_ubi = ft.TextField(label="Ubicación en almacén")
    ref_stk = ft.TextField(
        label="Stock inicial",
        keyboard_type=ft.KeyboardType.NUMBER,
        value="1",
    )

    def guardar_refaccion(e):
        if not ref_cod.value or not ref_nom.value:
            mostrar_mensaje(
                "Código y Nombre son obligatorios", ft.Colors.ORANGE_700
            )
            return
        try:
            stock_val = int(ref_stk.value or 0)
        except ValueError:
            mostrar_mensaje(
                "El stock debe ser un número entero", ft.Colors.ORANGE_700
            )
            return

        payload = {
            "codigo": ref_cod.value.strip().upper(),
            "nombre": ref_nom.value.strip(),
            "categoria": ref_cat.value.strip(),
            "palabras_clave": ref_kw.value.strip(),
            "ubicacion": ref_ubi.value.strip(),
            "stock": stock_val,
        }
        try:
            res = httpx.post(
                f"{SUPABASE_URL}/refacciones",
                json=payload,
                headers=HEADERS,
                timeout=10,
                verify=certifi.where(),
            )
            if res.status_code in (200, 201):
                mostrar_mensaje("Refacción guardada en la nube")
                ref_cod.value = ""
                ref_nom.value = ""
                ref_cat.value = ""
                ref_kw.value = ""
                ref_ubi.value = ""
                ref_stk.value = "1"
                cargar_refacciones()
            else:
                mostrar_mensaje(f"Error: {res.text}", ft.Colors.RED_700)
        except Exception as ex:
            mostrar_mensaje(f"Error de red: {ex}", ft.Colors.RED_700)

    vista_alta_ref = ft.Column(
        [
            ft.Text(
                "Registrar Nueva Refacción", size=18, weight=ft.FontWeight.BOLD
            ),
            ref_cod,
            ref_nom,
            ref_cat,
            ref_kw,
            ref_ubi,
            ref_stk,
            ft.ElevatedButton(
                "Guardar Refacción",
                icon=ft.Icons.SAVE,
                on_click=guardar_refaccion,
                width=350,
            ),
        ],
        spacing=10,
    )

    # ==========================================
    # NAVEGACIÓN PRINCIPAL
    # ==========================================
    contenedor = ft.Container(content=vista_fallas, expand=True)

    def cambiar_tab(e):
        idx = e.control.selected_index
        if idx == 0:
            contenedor.content = vista_fallas
        elif idx == 1:
            contenedor.content = vista_refacciones
            cargar_refacciones(txt_buscar.value)
        elif idx == 2:
            contenedor.content = vista_alta_ref
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        on_change=cambiar_tab,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.BUILD, label="Reportar Falla"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.SEARCH, label="Refacciones"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.ADD_BOX, label="Nueva Ref."
            ),
        ],
    )

    page.add(contenedor)


ft.run(main)
