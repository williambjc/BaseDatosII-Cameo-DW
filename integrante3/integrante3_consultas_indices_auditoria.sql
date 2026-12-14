-- =====================================================================
-- Integrante 3: Consultas analíticas, índices y validación de datos
-- Autor: Nicolás Pazos
-- Base: cameo_dw (PostgreSQL)
-- Nota: la auditoría lee cameo_oltp desde cameo_dw con la extensión dblink.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS dblink;

-- ---------------------------------------------------------------------
-- 1. ÍNDICES
-- Índices sobre las claves foráneas de la tabla de hechos: aceleran los
-- JOIN con cada dimensión y los GROUP BY por artista, fecha, fan y tipo.
-- ---------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_fact_tiempo_creacion ON fact_solicitudes_video(sk_tiempo_creacion);
CREATE INDEX IF NOT EXISTS idx_fact_artista         ON fact_solicitudes_video(sk_artista);
CREATE INDEX IF NOT EXISTS idx_fact_fan             ON fact_solicitudes_video(sk_fan);
CREATE INDEX IF NOT EXISTS idx_fact_tipo_solicitud  ON fact_solicitudes_video(sk_tipo_solicitud);

-- Índice compuesto en dim_fan para reportes por región (jerarquía País -> Ciudad)
CREATE INDEX IF NOT EXISTS idx_dim_fan_pais ON dim_fan(pais, ciudad);

-- Verificación de índices creados
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE tablename IN ('fact_solicitudes_video', 'dim_fan')
ORDER BY tablename, indexname;

-- ---------------------------------------------------------------------
-- 2. CONSULTAS ANALÍTICAS (KPIs)
-- ---------------------------------------------------------------------

-- KPI A: Ingresos, comisión, SLA, rating y tasa de entrega por artista y mes
SELECT da.nombre_artista,
       t.anio,
       t.mes,
       t.nombre_mes,
       COUNT(*)                                 AS pedidos,
       SUM(f.monto_pagado_usd)                  AS ingresos_usd,
       SUM(f.comision_plataforma_usd)           AS comision_usd,
       ROUND(AVG(f.horas_entrega), 2)           AS horas_entrega_prom,
       ROUND(AVG(f.calificacion), 2)            AS rating_prom,
       ROUND(AVG(f.es_entregado) * 100, 1)      AS tasa_entrega_pct
FROM fact_solicitudes_video f
JOIN dim_artista da ON da.sk_artista = f.sk_artista
JOIN dim_tiempo  t  ON t.sk_tiempo  = f.sk_tiempo_creacion
GROUP BY da.nombre_artista, t.anio, t.mes, t.nombre_mes
ORDER BY t.anio, t.mes, ingresos_usd DESC;

-- KPI B: Ingresos por país (solo pedidos entregados)
SELECT f2.pais,
       COUNT(*)                       AS pedidos,
       SUM(h.monto_pagado_usd)        AS ingresos_usd,
       SUM(h.comision_plataforma_usd) AS comision_usd
FROM fact_solicitudes_video h
JOIN dim_fan f2 ON h.sk_fan = f2.sk_fan
WHERE h.es_entregado = 1
GROUP BY f2.pais
ORDER BY ingresos_usd DESC;

-- KPI C: Clientes frecuentes y nivel de fidelidad
SELECT f2.nombre_completo,
       f2.pais,
       COUNT(*)                          AS pedidos,
       SUM(h.monto_pagado_usd)           AS gasto_usd,
       ROUND(AVG(h.monto_pagado_usd), 2) AS ticket_promedio_usd,
       CASE WHEN COUNT(*) >= 3 THEN 'VIP'
            WHEN COUNT(*) = 2  THEN 'Recurrente'
            ELSE 'Nuevo' END             AS nivel_fidelidad
FROM fact_solicitudes_video h
JOIN dim_fan f2 ON h.sk_fan = f2.sk_fan
WHERE h.es_entregado = 1
GROUP BY f2.sk_fan, f2.nombre_completo, f2.pais
ORDER BY gasto_usd DESC;

-- ---------------------------------------------------------------------
-- 3. PLAN DE EJECUCIÓN (EXPLAIN ANALYZE)
-- Con pocas filas PostgreSQL prefiere Seq Scan (leer la tabla entera es
-- más barato). Se desactiva temporalmente para comprobar que el
-- planificador SÍ puede usar los índices cuando el volumen crezca.
-- ---------------------------------------------------------------------
EXPLAIN ANALYZE
SELECT da.nombre_artista, SUM(f.monto_pagado_usd) AS ingresos_usd
FROM fact_solicitudes_video f
JOIN dim_artista da ON da.sk_artista = f.sk_artista
WHERE f.sk_artista = 1
GROUP BY da.nombre_artista;

SET enable_seqscan = off;

EXPLAIN ANALYZE
SELECT da.nombre_artista, SUM(f.monto_pagado_usd) AS ingresos_usd
FROM fact_solicitudes_video f
JOIN dim_artista da ON da.sk_artista = f.sk_artista
WHERE f.sk_artista = 1
GROUP BY da.nombre_artista;

SET enable_seqscan = on;

-- ---------------------------------------------------------------------
-- 4. AUDITORÍA / RECONCILIACIÓN OLTP vs DW
-- ---------------------------------------------------------------------

-- 4.1 Problema: comparación directa por codigo_pedido (NO cuadra)
WITH oltp AS (
    SELECT * FROM dblink('dbname=cameo_oltp user=' || current_user,
        'SELECT codigo_pedido, COUNT(*), SUM(monto_pagado)
         FROM solicitud GROUP BY codigo_pedido')
    AS t(codigo VARCHAR, filas BIGINT, monto NUMERIC)
)
SELECT COALESCE(o.codigo, f.codigo_pedido) AS codigo_pedido,
       o.filas                             AS filas_oltp,
       o.monto                             AS monto_oltp,
       f.monto_pagado_usd                  AS monto_dw,
       CASE WHEN o.monto = f.monto_pagado_usd THEN 'OK'
            ELSE 'DIFERENCIA' END          AS resultado
FROM oltp o
FULL JOIN fact_solicitudes_video f ON f.codigo_pedido = o.codigo
ORDER BY 1;

-- 4.2 Solución: auditoría con el OLTP depurado (un registro por pedido)
WITH oltp AS (
    SELECT * FROM dblink('dbname=cameo_oltp user=' || current_user,
        'SELECT DISTINCT ON (codigo_pedido) codigo_pedido, monto_pagado
         FROM solicitud ORDER BY codigo_pedido, id_solicitud')
    AS t(codigo VARCHAR, monto NUMERIC)
)
SELECT COALESCE(o.codigo, f.codigo_pedido) AS codigo_pedido,
       o.monto                             AS monto_oltp,
       f.monto_pagado_usd                  AS monto_dw,
       CASE WHEN o.monto = f.monto_pagado_usd THEN 'OK'
            ELSE 'DIFERENCIA' END          AS resultado
FROM oltp o
FULL JOIN fact_solicitudes_video f ON f.codigo_pedido = o.codigo
ORDER BY 1;

-- 4.3 Cuadre de totales: OLTP crudo vs OLTP depurado vs DW
SELECT 'OLTP crudo' AS fuente, t.pedidos, t.monto_total
FROM dblink('dbname=cameo_oltp user=' || current_user,
     'SELECT COUNT(*), SUM(monto_pagado) FROM solicitud')
     AS t(pedidos BIGINT, monto_total NUMERIC)
UNION ALL
SELECT 'OLTP depurado', t.pedidos, t.monto_total
FROM dblink('dbname=cameo_oltp user=' || current_user,
     'SELECT COUNT(*), SUM(monto_pagado) FROM (
         SELECT DISTINCT ON (codigo_pedido) codigo_pedido, monto_pagado
         FROM solicitud ORDER BY codigo_pedido, id_solicitud) x')
     AS t(pedidos BIGINT, monto_total NUMERIC)
UNION ALL
SELECT 'DW (fact_solicitudes_video)', COUNT(*), SUM(monto_pagado_usd)
FROM fact_solicitudes_video;
