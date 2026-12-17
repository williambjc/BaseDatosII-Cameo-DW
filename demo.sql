-- Ejecutar con psql en una base de pruebas vacía. No deja cambios.
\set ON_ERROR_STOP on
BEGIN;
CREATE SCHEMA demo_cameo;
SET LOCAL search_path TO demo_cameo;
\ir cameo_dw.sql
INSERT INTO dim_tiempo VALUES (1,'2026-12-01',2026,4,12,'Diciembre',1,false),(2,'2026-12-02',2026,4,12,'Diciembre',2,false);
INSERT INTO dim_artista VALUES (1,1,'Artista de prueba','Música',50,true);
INSERT INTO dim_fan VALUES (1,1,'Cliente de prueba','demo@example.org','Ecuador','Guayaquil');
INSERT INTO dim_tipo_solicitud VALUES (1,'Cumpleaños',false,'Entregado'),(2,'Saludo',false,'Pendiente');
INSERT INTO fact_solicitudes_video VALUES
(1,'PED-001',1,2,1,1,1,50,10,40,90,24,5,1),
(2,'PED-002',1,NULL,1,1,2,50,10,40,NULL,NULL,NULL,0);
\ir validacion_estrella.sql
CREATE TEMP TABLE categoria(id int);
CREATE TEMP TABLE usuario(id int);
CREATE TEMP TABLE artista(id int);
CREATE TEMP TABLE transacciones(id int);
CREATE TEMP TABLE resenas(id int);
CREATE TEMP TABLE solicitud(id_solicitud int,codigo_pedido text);
CREATE TEMP TABLE entrega(id_solicitud int,duracion_segundos int);
INSERT INTO solicitud VALUES(1,'PED-001'),(2,'PED-002');
INSERT INTO entrega VALUES(1,90);
\ir conteo_tablas.sql
\ir verificacion_pedidos.sql
ROLLBACK;
