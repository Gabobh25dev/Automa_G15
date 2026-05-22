-- Habilitar la extensión pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Tabla de documentos con embeddings para RAG
CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    content     TEXT NOT NULL,
    embedding   VECTOR(384),
    metadata    JSONB,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índice ivfflat para búsqueda por similitud coseno
CREATE INDEX IF NOT EXISTS idx_documents_embedding
    ON documents USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- =============================================================================
-- Documentos semilla — políticas y catálogo del centro de idiomas
-- (en producción los embeddings se generan vía sentence-transformers
-- desde el ingestor, aquí solo se almacena el contenido base)
-- =============================================================================
INSERT INTO documents (content, metadata) VALUES
    ('El proceso de matrícula consta de 4 pasos: 1) registrar tus datos (DNI obligatorio), 2) elegir idioma y nivel, 3) elegir sección con horario, 4) pagar la matrícula vía Mercado Pago.',
     '{"categoria":"proceso","fuente":"manual_matricula"}'::jsonb),
    ('Las clases son presenciales o virtuales. Las virtuales se dictan por Google Meet. Los enlaces se envían el día previo a la primera clase por WhatsApp y correo.',
     '{"categoria":"modalidades","fuente":"manual_alumno"}'::jsonb),
    ('La política de devolución permite reembolso del 100% si se solicita antes del inicio del curso, 50% durante la primera semana y 0% después de la segunda semana de clases.',
     '{"categoria":"politicas","fuente":"reglamento"}'::jsonb),
    ('Para obtener el certificado el estudiante debe asistir al menos al 75% de las clases y obtener una nota final mayor o igual a 13 sobre 20.',
     '{"categoria":"certificacion","fuente":"reglamento"}'::jsonb),
    ('Los niveles que ofrecemos siguen el Marco Común Europeo de Referencia (MCER): A1, A2, B1, B2, C1 y C2. Si no sabes en qué nivel estás, puedes solicitar una prueba de clasificación gratuita.',
     '{"categoria":"niveles","fuente":"manual_alumno"}'::jsonb),
    ('Métodos de pago aceptados: Yape, Plin, transferencia bancaria, tarjeta de crédito o débito vía Mercado Pago. El monto mínimo para procesar un pago es de S/10.00.',
     '{"categoria":"pagos","fuente":"manual_matricula"}'::jsonb),
    ('Los descuentos disponibles son: 10% por matrícula anticipada (más de 30 días antes del inicio), 15% para grupos familiares y 20% para estudiantes universitarios con carnet vigente.',
     '{"categoria":"descuentos","fuente":"campana_2026"}'::jsonb)
    ON CONFLICT DO NOTHING;
