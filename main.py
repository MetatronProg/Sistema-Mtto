    # --- HOJA 3: KPIs Y OEE QUINCENAL (14 DÍAS) ---
    fecha_14d = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
    df_14d = df_tm[df_tm["fecha"] >= fecha_14d] if not df_tm.empty else df_tm

    dias_quincena = 12
    min_turno = TURNOS_MINUTOS.get(turno_filtro, 480.0) if turno_filtro != "TODOS" else 480.0
    tiempo_planificado = min_turno * dias_quincena

    total_tm_14d = df_14d["tiempo_muerto_min"].sum() if not df_14d.empty else 0.0
    num_fallas_14d = len(df_14d)

    disponibilidad = max(0.0, ((tiempo_planificado - total_tm_14d) / tiempo_planificado) * 100.0)
    oee_global = disponibilidad * 0.90
    mttr = (total_tm_14d / num_fallas_14d) if num_fallas_14d > 0 else 0.0
    mtbf = ((tiempo_planificado - total_tm_14d) / num_fallas_14d) if num_fallas_14d > 0 else tiempo_planificado

    if not df_14d.empty:
        eventos = (df_14d["linea_maquina"] + " - " + df_14d["descripcion_falla"]).tolist()
        falla_rep, conteo_rep = Counter(eventos).most_common(1)[0]
        maq_rep, conteo_maq = Counter(df_14d["linea_maquina"].tolist()).most_common(1)[0]
    else:
        falla_rep, conteo_rep = "Sin fallas en los últimos 14 días", 0
        maq_rep, conteo_maq = "N/A", 0

    df_kpis = pd.DataFrame({
        "Indicador (Últimos 14 Días)": [
            "Disponibilidad (%)",
            "OEE Quincenal (%)",
            "MTTR Promedio (Min)",
            "Tiempo Muerto Total 14d (Min)",
            "MTBF Confiabilidad (Min)",
        ],
        "Valor": [
            round(disponibilidad, 1),
            round(oee_global, 1),
            round(mttr, 1),
            round(total_tm_14d, 1),
            round(mtbf, 1),
        ],
        "Análisis y Uso en Mantenimiento": [
            f"Tiempo operativo real frente a {int(tiempo_planificado)} min planificados en 14 días.",
            "Eficiencia General calculada con factor fijo del 90% en Rendimiento/Calidad.",
            "Tiempo medio de reparación desde el reporte hasta la entrega del equipo.",
            f"Total acumulado en {num_fallas_14d} eventos. Falla más repetitiva: {falla_rep} ({conteo_rep} veces).",
            f"Tiempo medio entre fallas. Equipo con más reincidencia: {maq_rep} ({conteo_maq} paros).",
        ],
    })

    # --- HOJA 4: FALTANTES Y OBSOLETAS ---
    df_falt = obtener_tabla_supabase("solicitudes_refacciones?select=*&order=id.desc")
    cols_falt = [
        "fecha", "estatus", "especialidad", "motivo", "tipo_refaccion",
        "numero_parte", "numero_modelo", "descripcion", "linea_maquina",
        "tecnico", "foto_url"
    ]
    if not df_falt.empty:
        df_falt = df_falt[[c for c in cols_falt if c in df_falt.columns]]
    else:
        df_falt = pd.DataFrame(columns=cols_falt)

    # --- HOJA 5: VACACIONES Y COBERTURAS ---
    df_vac = obtener_tabla_supabase("vacaciones?select=*&order=id.desc")
    cols_vac = [
        "tecnico_nombre", "nomina", "turno", "telefono", "estatus",
        "total_dias", "dias_en_contra", "dias_solicitados",
        "tecnico_cubre", "nota_admin"
    ]
    if not df_vac.empty:
        if "dias_solicitados" in df_vac.columns:
            df_vac["dias_solicitados"] = df_vac["dias_solicitados"].apply(
                lambda x: ", ".join(x) if isinstance(x, list) else str(x)
            )
        df_vac = df_vac[[c for c in cols_vac if c in df_vac.columns]]
    else:
        df_vac = pd.DataFrame(columns=cols_vac)

    # --- EXPORTAR LAS 5 HOJAS A EXCEL ---
    with pd.ExcelWriter(EXCEL_NAME, engine="openpyxl") as writer:
        df_ref.to_excel(writer, sheet_name="1_Refacciones", index=False)
        df_tm.to_excel(writer, sheet_name="2_Tiempos_Muertos", index=False)
        df_kpis.to_excel(writer, sheet_name="3_KPIs_y_OEE_14D", index=False)
        df_falt.to_excel(writer, sheet_name="4_Faltantes_Obsoletas", index=False)
        df_vac.to_excel(writer, sheet_name="5_Vacaciones_Coberturas", index=False)

    # --- DAR ESTILO Y AGREGAR GRÁFICA ---
    wb = openpyxl.load_workbook(EXCEL_NAME)
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for sheet in wb.worksheets:
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = header_font
        for col in sheet.columns:
            max_length = max(len(str(cell.value or "")) for cell in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max_length + 5, 65)

    ws_kpi = wb["3_KPIs_y_OEE_14D"]
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "KPIs Quincenales de Mantenimiento (Cambio de Turno)"
    chart.y_axis.title = "Valor / %"
    chart.x_axis.title = "Indicador"

    data = Reference(ws_kpi, min_col=2, min_row=1, max_row=6)
    cats = Reference(ws_kpi, min_col=1, min_row=2, max_row=6)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    ws_kpi.add_chart(chart, "A9")
    wb.save(EXCEL_NAME)

    print(f"\n✅ Excel actualizado con las 5 pestañas en:\n   {EXCEL_NAME}")
    print(f"⚠️ Falla más repetitiva (14d): {falla_rep} ({conteo_rep} veces)")

if __name__ == "__main__":
    print("=== BITÁCORA CENTRALIZADA MTTO BIELAS (5 PESTAÑAS) ===")
    kw = input("Filtrar refacciones por palabra clave (Enter para todas): ").strip()
    fecha = input("Filtrar fallas por fecha YYYY-MM-DD (Enter para todas): ").strip()
    print("Turnos: 1 = Diurno (8h) | 2 = Vespertino (7.5h) | 3 = Nocturno (8.5h) | Enter = Todos")
    t_op = input("Elige turno (1/2/3/Enter): ").strip()
    mapa_turnos = {"1": "1ro Diurno (8.0h)", "2": "2do Vespertino (7.5h)", "3": "3ro Nocturno (8.5h)"}
    try:
        descargar_y_generar_excel(palabra_clave=kw, filtro_fecha=fecha, turno_filtro=mapa_turnos.get(t_op, "TODOS"))
    except PermissionError:
        print("❌ Cierra 'Bitacora_Mantenimiento_Nube.xlsx' antes de volver a generarlo.")
