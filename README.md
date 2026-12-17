# Cameo DW · Análisis de pedidos de video

Materia: Bases de Datos II | Periodo: 2026-2 | Estado: En desarrollo

## Equipo de trabajo

[Briana Chang](https://github.com/brichang625) · [williambjc](https://github.com/williambjc) · [Josenuv21](https://github.com/Josenuv21). Mi aporte se centró en el conteo de las tablas de origen y la verificación de pedidos y entregas.

## Capturas / Demo

![Panel de consulta de Cameo DW](docs/screenshots/main.png)

La selección de la captura reúne dos pedidos por 288 USD, con 48 USD de comisión. La prueba SQL siguiente usa otros datos, ficticios, para comprobar una entrega pendiente.

## Funcionalidad

- [x] Crear las dimensiones y la tabla de hechos. [Commit](https://github.com/williambjc/BaseDatosII-Cameo-DW/commit/303101cb15655fb8fa5ef6b0ba61f0c89fd96372)
- [x] Contrastar el conteo de filas con los pedidos distintos. [Commit](https://github.com/williambjc/BaseDatosII-Cameo-DW/commit/b6c13b7c1767e048c72433d172365609561f23ab)
- [x] Comprobar la relación entre pedidos y entregas. [Commit](https://github.com/williambjc/BaseDatosII-Cameo-DW/commit/55c80f0287b1bbd48ee45a7671a94414c274003a)
- [x] Normalizar datos durante la carga. [Commit](https://github.com/williambjc/BaseDatosII-Cameo-DW/commit/f4a625ec9205a3ae5d1b96b385e9458c864ca750)
- [x] Visualizar resultados en el panel. [Commit](https://github.com/williambjc/BaseDatosII-Cameo-DW/commit/9fb725af5564b1ffc812edab37c53567b477d258)

## Tecnologías

`PostgreSQL` | `Python` | `Flask` | `psycopg2`

## Ejecución

```bash
git clone https://github.com/williambjc/BaseDatosII-Cameo-DW.git
cd BaseDatosII-Cameo-DW
```

Con PostgreSQL y permisos para crear una base local, ejecuta desde la raíz:

```bash
createdb cameo_prueba
psql -X -d cameo_prueba -f demo.sql
```

La prueba crea un esquema temporal de demostración, ejecuta las cuatro consultas y revierte la transacción. Se esperan dos pedidos y una entrega. PED-002 debe conservar la fecha de entrega nula.

Para el panel completo necesitas la base operativa `cameo_oltp` ya poblada, que no se distribuye aquí, y una base vacía `cameo_dw`. Configura la conexión local de `DB_CONFIG` en `etl_cameo.py` sin publicar credenciales.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install Flask psycopg2-binary
psql -d cameo_dw -f cameo_dw.sql
python etl_cameo.py
python app_dashboard.py
```

Abre http://127.0.0.1:5000 en el entorno local.

## Métricas de Progreso

| Indicador | Valor |
|---|---:|
| [Commits totales](https://github.com/williambjc/BaseDatosII-Cameo-DW/commits/main/) | 8 |
| [Issues](https://github.com/williambjc/BaseDatosII-Cameo-DW/issues?q=is%3Aissue) / [PRs fusionados](https://github.com/williambjc/BaseDatosII-Cameo-DW/pulls?q=is%3Apr+is%3Amerged) | 0 / 1 |
| Cobertura de pruebas | Sin medir |
| Última actualización | 2026-12-17 |

Rama `main`. Incluye la integración de esta documentación.

## Reflexión y Aprendizajes

- **Habilidades desarrolladas.** Aprendí a distinguir la cantidad de filas de la cantidad de pedidos únicos antes de validar el almacén de datos.

- **Qué funcionó bien.** Al contrastar PED-001 y PED-002 comprobé por qué una unión externa conserva la solicitud sin entrega. El ejemplo devuelve dos pedidos y una entrega.

- **Qué se podría mejorar.** Automatizaría la conciliación de importes y pedidos distintos después de cada carga para detectar duplicados y registros omitidos.

- **Conceptos clave aplicados.** Granularidad de la tabla de hechos, dimensiones, claves sustitutas, ETL y LEFT JOIN.
