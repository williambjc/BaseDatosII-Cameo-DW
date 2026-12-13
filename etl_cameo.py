from datetime import datetime
import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "user": "postgres",
    "password": "12345",
}

MESES_ES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def normalizar_pais(pais):
    if not pais:
        return "No especificado"
    limpio = pais.strip().lower()
    mapa = {
        "ec": "Ecuador",
        "ecuador": "Ecuador",
        "usa": "Estados Unidos",
        "ee.uu.": "Estados Unidos",
        "estados unidos": "Estados Unidos",
        "colombia": "Colombia",
    }
    return mapa.get(limpio, pais.strip().title())


def asegurar_dim_tiempo(cur_dw, fecha_dt):
    if not fecha_dt:
        return None
    fecha_d = fecha_dt.date()
    cur_dw.execute("SELECT sk_tiempo FROM dim_tiempo WHERE fecha = %s", (fecha_d,))
    row = cur_dw.fetchone()
    if row:
        return row[0]

    anio = fecha_d.year
    mes = fecha_d.month
    trimestre = (mes - 1) // 3 + 1
    dia = fecha_d.day
    es_fin_semana = fecha_d.weekday() >= 5
    nombre_mes = MESES_ES[mes]

    cur_dw.execute(
        """
        INSERT INTO dim_tiempo (fecha, anio, trimestre, mes, nombre_mes, dia, es_fin_semana)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING sk_tiempo
        """,
        (fecha_d, anio, trimestre, mes, nombre_mes, dia, es_fin_semana),
    )
    return cur_dw.fetchone()[0]


def run_etl():
    conn_oltp = psycopg2.connect(dbname="cameo_oltp", **DB_CONFIG)
    conn_dw = psycopg2.connect(dbname="cameo_dw", **DB_CONFIG)

    cur_oltp = conn_oltp.cursor()
    cur_dw = conn_dw.cursor()

    try:
        cur_oltp.execute("""
            SELECT
                a.id_artista,
                CONCAT(u.nombre, ' ', u.apellido) AS nombre_artista,
                c.nombre AS categoria,
                a.tarifa_actual,
                a.estado_disponibilidad
            FROM artista a
            JOIN usuario u ON u.id_usuario = a.id_usuario
            JOIN categoria c ON c.id_categoria = a.id_categoria
        """)
        for id_art, nom_art, cat, tarifa, disp in cur_oltp.fetchall():
            cur_dw.execute(
                """
                INSERT INTO dim_artista (id_artista_oltp, nombre_artista, categoria, tarifa_actual, estado_disponibilidad)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id_artista_oltp) DO UPDATE SET
                    nombre_artista = EXCLUDED.nombre_artista,
                    categoria = EXCLUDED.categoria,
                    tarifa_actual = EXCLUDED.tarifa_actual,
                    estado_disponibilidad = EXCLUDED.estado_disponibilidad
                """,
                (id_art, nom_art, cat, tarifa, disp),
            )

        cur_oltp.execute("""
            SELECT id_usuario, nombre, apellido, email, pais, ciudad
            FROM usuario
        """)
        for id_u, nom, ape, email, pais, ciudad in cur_oltp.fetchall():
            nombre_completo = f"{nom.strip()} {ape.strip()}"
            pais_norm = normalizar_pais(pais)
            ciudad_limpia = (ciudad or "No especificada").strip().title()
            cur_dw.execute(
                """
                INSERT INTO dim_fan (id_fan_oltp, nombre_completo, email, pais, ciudad)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id_fan_oltp) DO UPDATE SET
                    nombre_completo = EXCLUDED.nombre_completo,
                    email = EXCLUDED.email,
                    pais = EXCLUDED.pais,
                    ciudad = EXCLUDED.ciudad
                """,
                (id_u, nombre_completo, email.strip().lower(), pais_norm, ciudad_limpia),
            )

        cur_oltp.execute("""
            WITH solicitudes_unicas AS (
                SELECT DISTINCT ON (s.codigo_pedido)
                    s.id_solicitud,
                    s.codigo_pedido,
                    s.id_fan,
                    s.id_artista,
                    s.ocasion,
                    s.es_express_24h,
                    s.monto_pagado,
                    s.estado,
                    s.fecha_creacion
                FROM solicitud s
                ORDER BY s.codigo_pedido, s.id_solicitud ASC
            )
            SELECT
                su.codigo_pedido,
                su.id_fan,
                su.id_artista,
                su.ocasion,
                su.es_express_24h,
                su.estado,
                su.monto_pagado,
                t.comision_plataforma,
                t.monto_neto_artista,
                e.duracion_segundos,
                su.fecha_creacion,
                e.fecha_subida,
                r.calificacion
            FROM solicitudes_unicas su
            LEFT JOIN entrega e ON e.id_solicitud = su.id_solicitud
            LEFT JOIN transacciones t ON t.id_solicitud = su.id_solicitud
            LEFT JOIN resenas r ON r.id_solicitud = su.id_solicitud
        """)

        filas = cur_oltp.fetchall()
        for (
            cod_ped,
            id_fan_oltp,
            id_art_oltp,
            ocasion,
            express,
            estado,
            monto_pag,
            comision,
            neto_art,
            duracion,
            f_creacion,
            f_subida,
            calif,
        ) in filas:
            comision = comision or 0
            neto_art = neto_art or 0

            cur_dw.execute(
                """
                INSERT INTO dim_tipo_solicitud (ocasion, es_express_24h, estado_solicitud)
                VALUES (%s, %s, %s)
                ON CONFLICT (ocasion, es_express_24h, estado_solicitud) DO UPDATE SET
                    ocasion = EXCLUDED.ocasion
                RETURNING sk_tipo_solicitud
                """,
                (ocasion.strip().title(), bool(express), estado.strip().title()),
            )
            sk_tipo = cur_dw.fetchone()[0]

            sk_t_creacion = asegurar_dim_tiempo(cur_dw, f_creacion)
            sk_t_entrega = asegurar_dim_tiempo(cur_dw, f_subida)

            cur_dw.execute(
                "SELECT sk_artista FROM dim_artista WHERE id_artista_oltp = %s",
                (id_art_oltp,),
            )
            sk_artista = cur_dw.fetchone()[0]

            cur_dw.execute(
                "SELECT sk_fan FROM dim_fan WHERE id_fan_oltp = %s",
                (id_fan_oltp,),
            )
            sk_fan = cur_dw.fetchone()[0]

            horas_entrega = None
            if f_creacion and f_subida:
                horas_entrega = round(
                    (f_subida - f_creacion).total_seconds() / 3600.0, 2
                )

            es_entregado = 1 if estado.strip().lower() == "entregado" else 0

            cur_dw.execute(
                """
                INSERT INTO fact_solicitudes_video (
                    codigo_pedido, sk_tiempo_creacion, sk_tiempo_entrega,
                    sk_artista, sk_fan, sk_tipo_solicitud,
                    monto_pagado_usd, comision_plataforma_usd, monto_neto_artista_usd,
                    duracion_segundos, horas_entrega, calificacion, es_entregado
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_pedido) DO UPDATE SET
                    sk_tiempo_creacion = EXCLUDED.sk_tiempo_creacion,
                    sk_tiempo_entrega = EXCLUDED.sk_tiempo_entrega,
                    sk_artista = EXCLUDED.sk_artista,
                    sk_fan = EXCLUDED.sk_fan,
                    sk_tipo_solicitud = EXCLUDED.sk_tipo_solicitud,
                    monto_pagado_usd = EXCLUDED.monto_pagado_usd,
                    comision_plataforma_usd = EXCLUDED.comision_plataforma_usd,
                    monto_neto_artista_usd = EXCLUDED.monto_neto_artista_usd,
                    duracion_segundos = EXCLUDED.duracion_segundos,
                    horas_entrega = EXCLUDED.horas_entrega,
                    calificacion = EXCLUDED.calificacion,
                    es_entregado = EXCLUDED.es_entregado
                """,
                (
                    cod_ped,
                    sk_t_creacion,
                    sk_t_entrega,
                    sk_artista,
                    sk_fan,
                    sk_tipo,
                    monto_pag,
                    comision,
                    neto_art,
                    duracion,
                    horas_entrega,
                    calif,
                    es_entregado,
                ),
            )

        conn_dw.commit()
        print("ETL completado con éxito: dimensiones y hechos cargados.")
    except Exception as e:
        conn_dw.rollback()
        print("Error en ETL:", e)
        raise
    finally:
        cur_oltp.close()
        cur_dw.close()
        conn_oltp.close()
        conn_dw.close()


if __name__ == "__main__":
    run_etl()