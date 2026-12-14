--veerifica que solicitud tiene asociada cada entrega
SELECT
    s.id_solicitud,
    s.codigo_pedido,
    e.id_solicitud AS solicitud_en_entrega,
    e.duracion_segundos
FROM solicitud AS s
LEFT JOIN entrega AS e ON e.id_solicitud = s.id_solicitud
WHERE s.codigo_pedido IN ('PED-001', 'PED-002')
ORDER BY s.id_solicitud;
