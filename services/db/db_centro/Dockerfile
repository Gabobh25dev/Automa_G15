# Centro de Idiomas Transactional PostgreSQL DB
# Almacena estudiantes, cursos, secciones, matrículas, asistencias.

FROM postgres:16-alpine

# Copy init scripts (00_schema, 01_indexes, 02_fixed_data)
COPY init/ /docker-entrypoint-initdb.d/

# La imagen oficial de postgres ejecuta automáticamente los .sql/.sh
# encontrados en /docker-entrypoint-initdb.d/ al inicializar el cluster.
