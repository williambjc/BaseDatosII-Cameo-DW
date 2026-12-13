import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, render_template_string, request, url_for
from etl_cameo import DB_CONFIG, run_etl

app = Flask(__name__)

TABLAS_OLTP = [
    "solicitud",
    "usuario",
    "artista",
    "categoria",
    "entrega",
    "transacciones",
    "resenas",
]

TABLAS_DW = [
    "dim_tiempo",
    "dim_artista",
    "dim_fan",
    "dim_tipo_solicitud",
    "fact_solicitudes_video",
]


def get_conn(dbname):
    return psycopg2.connect(dbname=dbname, **DB_CONFIG)


def get_comparativa():
    conn_oltp = get_conn("cameo_oltp")
    conn_dw = get_conn("cameo_dw")
    try:
        with conn_oltp.cursor() as cur_o, conn_dw.cursor() as cur_d:
            cur_o.execute("SELECT COUNT(*) FROM solicitud")
            oltp_filas = cur_o.fetchone()[0] or 0

            cur_d.execute("SELECT COUNT(*) FROM fact_solicitudes_video")
            dw_filas = cur_d.fetchone()[0] or 0

            cur_o.execute("""
                SELECT codigo_pedido
                FROM solicitud
                GROUP BY codigo_pedido
                HAVING COUNT(*) > 1
                LIMIT 1
            """)
            dup_row = cur_o.fetchone()
            ejemplo_dup = (
                f"{dup_row[0]} aparece duplicado en OLTP → 1 fila en DW"
                if dup_row
                else "Sin códigos duplicados activos en OLTP"
            )

            cur_o.execute("""
                SELECT DISTINCT TRIM(pais)
                FROM usuario
                WHERE pais IS NOT NULL AND TRIM(pais) <> ''
                ORDER BY 1
            """)
            oltp_paises = ", ".join([r[0] for r in cur_o.fetchall()]) or "—"

            cur_d.execute("""
                SELECT DISTINCT TRIM(pais)
                FROM dim_fan
                WHERE pais IS NOT NULL AND TRIM(pais) <> ''
                ORDER BY 1
            """)
            dw_paises = ", ".join([r[0] for r in cur_d.fetchall()]) or "—"

            return {
                "oltp_filas_solicitud": oltp_filas,
                "dw_filas_hechos": dw_filas,
                "ejemplo_dup": ejemplo_dup,
                "oltp_paises_raw": oltp_paises,
                "dw_paises_norm": dw_paises,
            }
    finally:
        conn_oltp.close()
        conn_dw.close()


BASE_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Cameo.com DW — Panel Analítico</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {
            background-color: #121212;
            color: #e6e6e6;
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 24px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
        }
        .header h1 { margin: 0; font-size: 22px; }
        .sub { color: #9e9e9e; font-size: 12px; }
        .nav { display: flex; gap: 10px; margin-bottom: 20px; }
        .nav a {
            text-decoration: none;
            color: #e6e6e6;
            background: #1e1e1e;
            border: 1px solid #333;
            padding: 8px 14px;
            border-radius: 4px;
            font-size: 13px;
        }
        .nav a.active { background: #2b2b2b; border-color: #c62828; font-weight: bold; }
        .panel {
            background: #1b1b1b;
            border: 1px solid #2c2c2c;
            border-radius: 6px;
            padding: 16px;
            margin-bottom: 20px;
        }
        .filters { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; }
        input, select, button {
            background: #121212;
            color: #fff;
            border: 1px solid #3a3a3a;
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 13px;
        }
        button { background: #c62828; border-color: #c62828; cursor: pointer; font-weight: bold; }
        button:hover { background: #a81f1f; }
        .kpis {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 14px;
            margin-bottom: 20px;
        }
        .kpi {
            background: #1b1b1b;
            border: 1px solid #2c2c2c;
            border-radius: 6px;
            padding: 14px;
        }
        .kpi .label { font-size: 11px; color: #9e9e9e; text-transform: uppercase; }
        .kpi .val { font-size: 20px; font-weight: bold; margin-top: 6px; }
        .kpi .val.red { color: #ff5252; }
        .charts {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
            margin-bottom: 20px;
        }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td {
            padding: 9px 10px;
            border-bottom: 1px solid #2a2a2a;
            text-align: left;
        }
        th { color: #b0b0b0; font-size: 11px; text-transform: uppercase; }
        .badge-ok { background: #1b4332; color: #95d5b2; padding: 2px 7px; border-radius: 3px; font-size: 11px; }
        .badge-no { background: #4a1c1c; color: #ff8a80; padding: 2px 7px; border-radius: 3px; font-size: 11px; }
    </style>
</head>
<body>
    <div class="header">
        <div>
            <div class="sub" style="color:#ff5252; font-weight:bold;">CAMEO.COM — DATA WAREHOUSE (ESQUEMA ESTRELLA)</div>
            <h1>Panel de Consulta, Reportes y Exploración de Datos</h1>
        </div>
        <div class="sub">Mostrando {{ total_registros }} registro(s)</div>
    </div>

    <div class="nav">
        <a href="{{ url_for('dashboard') }}" class="{{ 'active' if vista == 'dw' else '' }}">1. DW y Dashboard (cameo_dw)</a>
        <a href="{{ url_for('ver_oltp') }}" class="{{ 'active' if vista == 'oltp' else '' }}">2. Probar Base OLTP (cameo_oltp)</a>
        <a href="{{ url_for('ver_etl') }}" class="{{ 'active' if vista == 'etl' else '' }}">3. Probar y Ejecutar ETL (OLTP → DW)</a>
    </div>

    {{ contenido | safe }}
</body>
</html>
"""


@app.route("/")
def dashboard():
    q = (request.args.get("q") or "").strip()
    categoria = request.args.get("categoria") or "Todas"
    ocasion = request.args.get("ocasion") or "Todas"
    estado = request.args.get("estado") or "Todas"

    where = []
    params = []

    if q:
        where.append("""
            (f.codigo_pedido ILIKE %s
             OR a.nombre_artista ILIKE %s
             OR fn.nombre_completo ILIKE %s)
        """)
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])
    else:
        if categoria != "Todas":
            where.append("a.categoria = %s")
            params.append(categoria)
        if ocasion != "Todas":
            where.append("t.ocasion = %s")
            params.append(ocasion)
        if estado != "Todas":
            where.append("t.estado_solicitud = %s")
            params.append(estado)

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    conn = get_conn("cameo_dw")
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT DISTINCT categoria FROM dim_artista ORDER BY categoria")
            categorias = [r["categoria"] for r in cur.fetchall()]

            cur.execute("SELECT DISTINCT ocasion FROM dim_tipo_solicitud ORDER BY ocasion")
            ocasiones = [r["ocasion"] for r in cur.fetchall()]

            cur.execute("SELECT DISTINCT estado_solicitud FROM dim_tipo_solicitud ORDER BY estado_solicitud")
            estados = [r["estado_solicitud"] for r in cur.fetchall()]

            cur.execute(f"""
                SELECT
                    f.codigo_pedido,
                    tc.fecha AS fecha_creacion,
                    a.nombre_artista,
                    a.categoria,
                    fn.nombre_completo AS cliente,
                    fn.pais,
                    fn.ciudad,
                    t.ocasion,
                    t.es_express_24h,
                    t.estado_solicitud,
                    f.monto_pagado_usd,
                    f.comision_plataforma_usd,
                    f.monto_neto_artista_usd,
                    f.horas_entrega,
                    f.calificacion,
                    f.es_entregado
                FROM fact_solicitudes_video f
                JOIN dim_artista a ON a.sk_artista = f.sk_artista
                JOIN dim_fan fn ON fn.sk_fan = f.sk_fan
                JOIN dim_tipo_solicitud t ON t.sk_tipo_solicitud = f.sk_tipo_solicitud
                JOIN dim_tiempo tc ON tc.sk_tiempo = f.sk_tiempo_creacion
                {where_sql}
                ORDER BY tc.fecha DESC, f.codigo_pedido DESC
            """, params)
            solicitudes = cur.fetchall()
    finally:
        conn.close()

    total_pedidos = len(solicitudes)
    ingresos_brutos = sum(float(r["monto_pagado_usd"] or 0) for r in solicitudes)
    comision_total = sum(float(r["comision_plataforma_usd"] or 0) for r in solicitudes)
    entregados = sum(int(r["es_entregado"] or 0) for r in solicitudes)
    tasa_entrega = (entregados / total_pedidos * 100.0) if total_pedidos else 0.0

    calificaciones = [float(r["calificacion"]) for r in solicitudes if r["calificacion"] is not None]
    rating_prom = (sum(calificaciones) / len(calificaciones)) if calificaciones else None

    ingresos_artista = {}
    for r in solicitudes:
        art = r["nombre_artista"]
        ingresos_artista[art] = ingresos_artista.get(art, 0.0) + float(r["monto_pagado_usd"] or 0)
    artistas_ordenados = sorted(ingresos_artista.items(), key=lambda x: x[1], reverse=True)

    meses_orden = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
    ]
    conteo_mes = {}
    for r in solicitudes:
        f_dt = r["fecha_creacion"]
        if f_dt:
            m_nombre = meses_orden[f_dt.month - 1]
            conteo_mes[m_nombre] = conteo_mes.get(m_nombre, 0) + 1
    meses_labels = [m for m in meses_orden if m in conteo_mes]
    meses_valores = [conteo_mes[m] for m in meses_labels]

    clientes_map = {}
    for r in solicitudes:
        cli = r["cliente"]
        if cli not in clientes_map:
            clientes_map[cli] = {
                "cliente": cli,
                "pais": r["pais"],
                "ciudad": r["ciudad"],
                "pedidos": 0,
                "gasto": 0.0,
            }
        clientes_map[cli]["pedidos"] += 1
        clientes_map[cli]["gasto"] += float(r["monto_pagado_usd"] or 0)
    clientes_top = sorted(clientes_map.values(), key=lambda x: x["gasto"], reverse=True)

    comp = get_comparativa()

    contenido = render_template_string("""
        <form method="get" class="panel filters">
            <input type="text" name="q" value="{{ q }}" placeholder="Ej: Kendry, Latido, Carlos, PED-001...">
            <button type="submit">Buscar</button>
            <span class="sub">Filtros por dimensión:</span>
            <select name="categoria" onchange="this.form.submit()">
                <option value="Todas">Categoría: Todas</option>
                {% for c in categorias %}
                    <option value="{{ c }}" {{ 'selected' if categoria == c else '' }}>{{ c }}</option>
                {% endfor %}
            </select>
            <select name="ocasion" onchange="this.form.submit()">
                <option value="Todas">Ocasión: Todas</option>
                {% for o in ocasiones %}
                    <option value="{{ o }}" {{ 'selected' if ocasion == o else '' }}>{{ o }}</option>
                {% endfor %}
            </select>
            <select name="estado" onchange="this.form.submit()">
                <option value="Todas">Estado: Todos</option>
                {% for e in estados %}
                    <option value="{{ e }}" {{ 'selected' if estado == e else '' }}>{{ e }}</option>
                {% endfor %}
            </select>
        </form>

        <div class="kpis">
            <div class="kpi"><div class="label">Pedidos únicos</div><div class="val">{{ total_pedidos }}</div></div>
            <div class="kpi"><div class="label">Ingresos brutos</div><div class="val red">${{ "%.2f"|format(ingresos_brutos) }}</div></div>
            <div class="kpi"><div class="label">Comisión Cameo</div><div class="val">${{ "%.2f"|format(comision_total) }}</div></div>
            <div class="kpi"><div class="label">Rating promedio</div><div class="val">{{ "%.1f / 5.0"|format(rating_prom) if rating_prom is not none else "Sin calif." }}</div></div>
            <div class="kpi"><div class="label">Tasa de entrega</div><div class="val">{{ "%.1f%%"|format(tasa_entrega) }}</div></div>
        </div>

        <div class="charts">
            <div class="panel">
                <div style="font-weight:bold; margin-bottom:10px;">Ingresos por Artista (USD)</div>
                <canvas id="chartArtistas" height="170"></canvas>
            </div>
            <div class="panel">
                <div style="font-weight:bold; margin-bottom:10px;">Tendencia Mensual de Pedidos</div>
                <canvas id="chartMeses" height="170"></canvas>
            </div>
        </div>

        <div class="panel">
            <div style="font-weight:bold; margin-bottom:10px;">Explorador de Solicitudes (Detalle DW)</div>
            <table>
                <thead>
                    <tr>
                        <th>Código</th><th>Fecha</th><th>Artista</th><th>Categoría</th>
                        <th>Cliente (Fan)</th><th>Ocasión</th><th>Express 24h</th>
                        <th>Tiempo entrega</th><th>Rating</th><th>Total (USD)</th><th>Estado</th>
                    </tr>
                </thead>
                <tbody>
                    {% for s in solicitudes %}
                    <tr>
                        <td><strong>{{ s.codigo_pedido }}</strong></td>
                        <td>{{ s.fecha_creacion }}</td>
                        <td>{{ s.nombre_artista }}</td>
                        <td>{{ s.categoria }}</td>
                        <td>{{ s.cliente }}</td>
                        <td>{{ s.ocasion }}</td>
                        <td>{{ "Sí" if s.es_express_24h else "No" }}</td>
                        <td>{{ "%.1f h"|format(s.horas_entrega) if s.horas_entrega is not none else "—" }}</td>
                        <td>{{ "%d ★"|format(s.calificacion) if s.calificacion is not none else "Sin calif." }}</td>
                        <td><strong>${{ "%.2f"|format(s.monto_pagado_usd) }}</strong></td>
                        <td>
                            {% if s.es_entregado == 1 %}
                                <span class="badge-ok">Entregado</span>
                            {% else %}
                                <span class="badge-no">{{ s.estado_solicitud }}</span>
                            {% endif %}
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        <div class="panel">
            <div style="font-weight:bold; margin-bottom:10px;">Reporte de Clientes Frecuentes (dim_fan)</div>
            <table>
                <thead>
                    <tr><th>Cliente</th><th>País</th><th>Ciudad</th><th>Pedidos</th><th>Gasto acumulado (USD)</th></tr>
                </thead>
                <tbody>
                    {% for cli in clientes_top %}
                    <tr>
                        <td>{{ cli.cliente }}</td>
                        <td>{{ cli.pais }}</td>
                        <td>{{ cli.ciudad }}</td>
                        <td>{{ cli.pedidos }}</td>
                        <td><strong>${{ "%.2f"|format(cli.gasto) }}</strong></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        <div class="panel">
            <div style="font-weight:bold; margin-bottom:10px;">Comparativa en vivo: Base Operacional (cameo_oltp) vs. Data Warehouse (cameo_dw)</div>
            <table>
                <thead>
                    <tr><th>Aspecto</th><th>cameo_oltp</th><th>cameo_dw</th><th>Ejemplo real de lo que pasa</th></tr>
                </thead>
                <tbody>
                    <tr>
                        <td><strong>Filas en solicitudes / hechos</strong></td>
                        <td>{{ comp.oltp_filas_solicitud }} filas</td>
                        <td><strong>{{ comp.dw_filas_hechos }} filas</strong></td>
                        <td>{{ comp.ejemplo_dup }}</td>
                    </tr>
                    <tr>
                        <td><strong>Países en usuarios / fans</strong></td>
                        <td>{{ comp.oltp_paises_raw }}</td>
                        <td><strong>{{ comp.dw_paises_norm }}</strong></td>
                        <td>Registros con ec o usa se unifican como Ecuador y Estados Unidos.</td>
                    </tr>
                    <tr>
                        <td><strong>Cálculo de entrega y reseñas</strong></td>
                        <td>Datos repartidos en varias tablas</td>
                        <td><strong>Métricas listas en hechos</strong></td>
                        <td>Calcula horas_entrega y es_entregado (1/0) sin repetir cálculos en cada reporte.</td>
                    </tr>
                </tbody>
            </table>
        </div>

        <script>
            const etiquetasPlugin = {
                id: 'etiquetasPlugin',
                afterDatasetsDraw(chart) {
                    const { ctx } = chart;
                    ctx.save();
                    ctx.font = 'bold 11px Arial';
                    ctx.fillStyle = '#ffffff';
                    chart.data.datasets.forEach((dataset, i) => {
                        const meta = chart.getDatasetMeta(i);
                        meta.data.forEach((bar, idx) => {
                            const val = dataset.data[idx];
                            const txt = chart.config.options.indexAxis === 'y'
                                ? '$' + Number(val).toFixed(2)
                                : val + ' pedido(s)';
                            ctx.fillText(txt, bar.x + 6, bar.y + 4);
                        });
                    });
                    ctx.restore();
                }
            };

            new Chart(document.getElementById('chartArtistas'), {
                type: 'bar',
                data: {
                    labels: {{ artistas_ordenados | map(attribute=0) | list | tojson }},
                    datasets: [{
                        label: 'USD',
                        data: {{ artistas_ordenados | map(attribute=1) | list | tojson }},
                        backgroundColor: '#c62828'
                    }]
                },
                options: {
                    indexAxis: 'y',
                    layout: { padding: { right: 55 } },
                    plugins: { legend: { display: false } },
                    scales: { x: { beginAtZero: true, grace: '10%' } }
                },
                plugins: [etiquetasPlugin]
            });

            new Chart(document.getElementById('chartMeses'), {
                type: 'line',
                data: {
                    labels: {{ meses_labels | tojson }},
                    datasets: [{
                        label: 'Pedidos',
                        data: {{ meses_valores | tojson }},
                        borderColor: '#5c9eff',
                        backgroundColor: 'rgba(92, 158, 255, 0.18)',
                        fill: true,
                        tension: 0.2
                    }]
                },
                options: {
                    layout: { padding: { right: 65, top: 10 } },
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, grace: '15%', ticks: { stepSize: 1 } } }
                },
                plugins: [etiquetasPlugin]
            });
        </script>
    """,
        q=q,
        categoria=categoria,
        ocasion=ocasion,
        estado=estado,
        categorias=categorias,
        ocasiones=ocasiones,
        estados=estados,
        solicitudes=solicitudes,
        total_pedidos=total_pedidos,
        ingresos_brutos=ingresos_brutos,
        comision_total=comision_total,
        rating_prom=rating_prom,
        tasa_entrega=tasa_entrega,
        artistas_ordenados=artistas_ordenados,
        meses_labels=meses_labels,
        meses_valores=meses_valores,
        clientes_top=clientes_top,
        comp=comp,
    )

    return render_template_string(
        BASE_HTML, vista="dw", total_registros=total_pedidos, contenido=contenido
    )


@app.route("/oltp")
def ver_oltp():
    tabla = request.args.get("tabla") or "solicitud"
    if tabla not in TABLAS_OLTP:
        tabla = "solicitud"

    conn = get_conn("cameo_oltp")
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(f"SELECT * FROM {tabla} LIMIT 100")
            filas = cur.fetchall()
    finally:
        conn.close()

    columnas = list(filas[0].keys()) if filas else []
    contenido = render_template_string("""
        <div class="panel filters">
            {% for t in tablas %}
                <a href="{{ url_for('ver_oltp', tabla=t) }}"
                   style="padding:6px 10px; border:1px solid #3a3a3a; border-radius:4px; text-decoration:none; color:#fff; background:{{ '#c62828' if t == tabla else '#121212' }};">
                    {{ t }}
                </a>
            {% endfor %}
        </div>
        <div class="panel">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <div>
                    <div style="font-weight:bold;">Tabla cruda: <code>{{ tabla }}</code></div>
                    <div class="sub">Consulta directa a la base operacional <code>cameo_oltp</code></div>
                </div>
                <div class="sub">{{ filas | length }} fila(s) mostradas</div>
            </div>
            <table>
                <thead><tr>{% for c in columnas %}<th>{{ c }}</th>{% endfor %}</tr></thead>
                <tbody>
                    {% for f in filas %}
                        <tr>{% for c in columnas %}<td>{{ f[c] }}</td>{% endfor %}</tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    """, tablas=TABLAS_OLTP, tabla=tabla, columnas=columnas, filas=filas)

    return render_template_string(
        BASE_HTML, vista="oltp", total_registros=len(filas), contenido=contenido
    )


@app.route("/etl", methods=["GET", "POST"])
def ver_etl():
    mensaje = None
    error = None
    if request.method == "POST":
        try:
            run_etl()
            mensaje = "Proceso ETL ejecutado correctamente desde cameo_oltp hacia cameo_dw."
        except Exception as exc:
            error = f"Error al ejecutar ETL: {exc}"

    conn_oltp = get_conn("cameo_oltp")
    conn_dw = get_conn("cameo_dw")
    try:
        with conn_oltp.cursor() as cur_o, conn_dw.cursor() as cur_d:
            conteos_oltp = []
            for t in TABLAS_OLTP:
                cur_o.execute(f"SELECT COUNT(*) FROM {t}")
                conteos_oltp.append((t, cur_o.fetchone()[0] or 0))

            conteos_dw = []
            for t in TABLAS_DW:
                cur_d.execute(f"SELECT COUNT(*) FROM {t}")
                conteos_dw.append((t, cur_d.fetchone()[0] or 0))
    finally:
        conn_oltp.close()
        conn_dw.close()

    total_dw = dict(conteos_dw).get("fact_solicitudes_video", 0)

    contenido = render_template_string("""
        <div class="panel">
            <div style="font-weight:bold; margin-bottom:8px;">Ejecución y Verificación del Proceso ETL</div>
            <p class="sub" style="margin-top:0;">
                Extrae desde <code>cameo_oltp</code>, deduplica pedidos por <code>codigo_pedido</code>,
                estandariza países, calcula métricas y carga el esquema estrella en <code>cameo_dw</code>.
            </p>
            {% if mensaje %}
                <p style="color:#95d5b2; font-weight:bold;">{{ mensaje }}</p>
            {% endif %}
            {% if error %}
                <p style="color:#ff8a80; font-weight:bold;">{{ error }}</p>
            {% endif %}
            <form method="post">
                <button type="submit">Ejecutar ETL ahora (OLTP → DW)</button>
            </form>
        </div>

        <div class="charts">
            <div class="panel">
                <div style="font-weight:bold; margin-bottom:10px;">Estado de Tablas Origen (cameo_oltp)</div>
                <table>
                    <thead>
                        <tr><th>Tabla OLTP</th><th>Filas actuales</th></tr>
                    </thead>
                    <tbody>
                        {% for tabla, total in conteos_oltp %}
                        <tr>
                            <td><code>{{ tabla }}</code></td>
                            <td><strong>{{ total }}</strong></td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>

            <div class="panel">
                <div style="font-weight:bold; margin-bottom:10px;">Estado de Tablas Destino (cameo_dw)</div>
                <table>
                    <thead>
                        <tr><th>Tabla Data Warehouse</th><th>Filas cargadas</th></tr>
                    </thead>
                    <tbody>
                        {% for tabla, total in conteos_dw %}
                        <tr>
                            <td><code>{{ tabla }}</code></td>
                            <td><strong>{{ total }}</strong></td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    """, mensaje=mensaje, error=error, conteos_oltp=conteos_oltp, conteos_dw=conteos_dw)

    return render_template_string(
        BASE_HTML, vista="etl", total_registros=total_dw, contenido=contenido
    )


if __name__ == "__main__":
    app.run(debug=True)