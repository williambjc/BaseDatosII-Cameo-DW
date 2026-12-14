-- Conteo de los datos de origen para el informe individual.
SELECT 'Categorías' AS dato, COUNT(*) AS cantidad FROM categoria
UNION ALL
SELECT 'Usuarios', COUNT(*) FROM usuario
UNION ALL
SELECT 'Artistas', COUNT(*) FROM artista
UNION ALL
SELECT 'Filas de solicitudes', COUNT(*) FROM solicitud
UNION ALL
SELECT 'Pedidos distintos', COUNT(DISTINCT codigo_pedido) FROM solicitud
UNION ALL
SELECT 'Entregas', COUNT(*) FROM entrega
UNION ALL
SELECT 'Transacciones', COUNT(*) FROM transacciones
UNION ALL
SELECT 'Reseñas', COUNT(*) FROM resenas;
