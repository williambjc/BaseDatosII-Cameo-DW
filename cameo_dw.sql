CREATE TABLE dim_tiempo (
    sk_tiempo SERIAL PRIMARY KEY,
    fecha DATE UNIQUE NOT NULL,
    anio INT NOT NULL,
    trimestre INT NOT NULL,
    mes INT NOT NULL,
    nombre_mes VARCHAR(20) NOT NULL,
    dia INT NOT NULL,
    es_fin_semana BOOLEAN NOT NULL
);

CREATE TABLE dim_artista (
    sk_artista SERIAL PRIMARY KEY,
    id_artista_oltp INT UNIQUE NOT NULL,
    nombre_artista VARCHAR(150) NOT NULL,
    categoria VARCHAR(80) NOT NULL,
    tarifa_actual NUMERIC(10,2) NOT NULL,
    estado_disponibilidad BOOLEAN NOT NULL
);

CREATE TABLE dim_fan (
    sk_fan SERIAL PRIMARY KEY,
    id_fan_oltp INT UNIQUE NOT NULL,
    nombre_completo VARCHAR(150) NOT NULL,
    email VARCHAR(120) NOT NULL,
    pais VARCHAR(60) NOT NULL,
    ciudad VARCHAR(60) NOT NULL
);

CREATE TABLE dim_tipo_solicitud (
    sk_tipo_solicitud SERIAL PRIMARY KEY,
    ocasion VARCHAR(50) NOT NULL,
    es_express_24h BOOLEAN NOT NULL,
    estado_solicitud VARCHAR(25) NOT NULL,
    UNIQUE (ocasion, es_express_24h, estado_solicitud)
);

CREATE TABLE fact_solicitudes_video (
    sk_solicitud SERIAL PRIMARY KEY,
    codigo_pedido VARCHAR(30) UNIQUE NOT NULL,
    sk_tiempo_creacion INT NOT NULL REFERENCES dim_tiempo(sk_tiempo),
    sk_tiempo_entrega INT REFERENCES dim_tiempo(sk_tiempo),
    sk_artista INT NOT NULL REFERENCES dim_artista(sk_artista),
    sk_fan INT NOT NULL REFERENCES dim_fan(sk_fan),
    sk_tipo_solicitud INT NOT NULL REFERENCES dim_tipo_solicitud(sk_tipo_solicitud),
    monto_pagado_usd NUMERIC(10,2) NOT NULL,
    comision_plataforma_usd NUMERIC(10,2) NOT NULL,
    monto_neto_artista_usd NUMERIC(10,2) NOT NULL,
    duracion_segundos INT,
    horas_entrega NUMERIC(8,2),
    calificacion INT,
    es_entregado INT NOT NULL
);

CREATE INDEX idx_fact_tiempo_creacion ON fact_solicitudes_video(sk_tiempo_creacion);
CREATE INDEX idx_fact_artista ON fact_solicitudes_video(sk_artista);
CREATE INDEX idx_fact_fan ON fact_solicitudes_video(sk_fan);
CREATE INDEX idx_fact_tipo_solicitud ON fact_solicitudes_video(sk_tipo_solicitud);
