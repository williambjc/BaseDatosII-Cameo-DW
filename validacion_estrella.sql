SELECT 
    f.codigo_pedido,
    tc.fecha AS fecha_creacion,
    te.fecha AS fecha_entrega,
    a.nombre_artista,
    a.categoria,
    fn.nombre_completo AS cliente,
    fn.pais,
    ts.ocasion,
    ts.estado_solicitud,
    f.monto_pagado_usd,
    f.horas_entrega,
    f.es_entregado
FROM fact_solicitudes_video f
JOIN dim_tiempo tc ON tc.sk_tiempo = f.sk_tiempo_creacion
LEFT JOIN dim_tiempo te ON te.sk_tiempo = f.sk_tiempo_entrega
JOIN dim_artista a ON a.sk_artista = f.sk_artista
JOIN dim_fan fn ON fn.sk_fan = f.sk_fan
JOIN dim_tipo_solicitud ts ON ts.sk_tipo_solicitud = f.sk_tipo_solicitud
ORDER BY tc.fecha DESC;
