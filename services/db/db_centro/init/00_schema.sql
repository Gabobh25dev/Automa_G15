-- =============================================================================
-- Schema for Centro de Idiomas Transactional PostgreSQL DB
-- Buenas prácticas:
--   - Catálogos normalizados (tipo_documento, idioma, nivel, modalidad,
--     estado_seccion, estado_matricula) en vez de VARCHAR sin control.
--   - Foreign keys con ON DELETE RESTRICT / SET NULL / CASCADE según caso.
--   - Triggers automáticos de updated_at en todas las tablas mutables.
--   - CHECK constraints en matrículas (fecha_inicio < fecha_fin).
-- =============================================================================

-- =============================================================================
-- 1. CATÁLOGOS MAESTROS
-- =============================================================================

-- Tipos de documento de identidad
CREATE TABLE IF NOT EXISTS tipo_documento (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(10) UNIQUE NOT NULL,
    nombre      VARCHAR(60)  NOT NULL,
    descripcion TEXT,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Idiomas ofertados (Inglés, Francés, Japonés, etc.)
CREATE TABLE IF NOT EXISTS idioma (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(20) UNIQUE NOT NULL,
    nombre      VARCHAR(50) NOT NULL,
    descripcion TEXT,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Niveles MCER (A1, A2, B1, B2, C1, C2) + niveles internos (Básico, Intermedio, Avanzado)
CREATE TABLE IF NOT EXISTS nivel (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(20) UNIQUE NOT NULL,
    nombre      VARCHAR(50) NOT NULL,
    descripcion TEXT,
    orden       SMALLINT NOT NULL,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Modalidad de clase (Presencial, Virtual, Híbrida)
CREATE TABLE IF NOT EXISTS modalidad (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(20) UNIQUE NOT NULL,
    nombre      VARCHAR(50) NOT NULL,
    descripcion TEXT,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Estados de sección/grupo (abierta, cupo lleno, cerrada, suspendida)
CREATE TABLE IF NOT EXISTS estado_seccion (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(20) UNIQUE NOT NULL,
    nombre      VARCHAR(50) NOT NULL,
    descripcion TEXT,
    orden       SMALLINT NOT NULL,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Estados de matrícula (pendiente, confirmada, retirada, completada)
CREATE TABLE IF NOT EXISTS estado_matricula (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      VARCHAR(20) UNIQUE NOT NULL,
    nombre      VARCHAR(50)  NOT NULL,
    descripcion TEXT,
    orden       SMALLINT NOT NULL,
    activo      BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- 2. TABLA DE ESTUDIANTES
-- =============================================================================

CREATE TABLE IF NOT EXISTS students (
    id                SERIAL PRIMARY KEY,
    whatsapp_number   VARCHAR(20) UNIQUE NOT NULL,
    name              VARCHAR(100),
    doc_identidad     VARCHAR(20),             -- Número de documento (DNI/CE/Pasaporte)
    id_tipo_documento SMALLINT,                -- FK: tipo_documento
    email             VARCHAR(120),
    fecha_nacimiento  DATE,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_students_tipo_documento
        FOREIGN KEY (id_tipo_documento)
        REFERENCES tipo_documento(id)
        ON DELETE SET NULL
);

-- =============================================================================
-- 3. TABLA DE DOCENTES
-- =============================================================================

CREATE TABLE IF NOT EXISTS teachers (
    id                SERIAL PRIMARY KEY,
    name              VARCHAR(100) NOT NULL,
    doc_identidad     VARCHAR(20),
    email             VARCHAR(120),
    telefono          VARCHAR(20),
    activo            BOOLEAN DEFAULT TRUE,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- 4. TABLA DE CURSOS (un curso = idioma + nivel)
-- =============================================================================

CREATE TABLE IF NOT EXISTS courses (
    id              SERIAL PRIMARY KEY,
    codigo          VARCHAR(30) UNIQUE NOT NULL,    -- p.ej. ENG-A1, FRA-B2
    nombre          VARCHAR(120) NOT NULL,
    id_idioma       SMALLINT NOT NULL,
    id_nivel        SMALLINT NOT NULL,
    descripcion     TEXT,
    duracion_horas  SMALLINT DEFAULT 60,
    precio_base     DECIMAL(10,2) NOT NULL,         -- costo base de la matrícula
    activo          BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_courses_idioma FOREIGN KEY (id_idioma) REFERENCES idioma(id) ON DELETE RESTRICT,
    CONSTRAINT fk_courses_nivel  FOREIGN KEY (id_nivel)  REFERENCES nivel(id)  ON DELETE RESTRICT
);

-- =============================================================================
-- 5. TABLA DE SECCIONES (un grupo concreto de un curso, con horario y docente)
-- =============================================================================

CREATE TABLE IF NOT EXISTS sections (
    id              SERIAL PRIMARY KEY,
    codigo          VARCHAR(30) UNIQUE NOT NULL,    -- p.ej. ENG-A1-2026-1-MAR
    id_curso        INTEGER NOT NULL,
    id_modalidad    SMALLINT NOT NULL,
    id_docente      INTEGER,                        -- FK opcional al docente asignado
    id_estado       SMALLINT NOT NULL DEFAULT 1,    -- ABIERTA
    cupo_maximo     SMALLINT DEFAULT 20,
    cupo_actual     SMALLINT DEFAULT 0,
    horario         VARCHAR(120),                   -- p.ej. "Lun-Mié-Vie 18:00-20:00"
    fecha_inicio    DATE NOT NULL,
    fecha_fin       DATE NOT NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_sections_curso     FOREIGN KEY (id_curso)     REFERENCES courses(id)         ON DELETE RESTRICT,
    CONSTRAINT fk_sections_modalidad FOREIGN KEY (id_modalidad) REFERENCES modalidad(id)       ON DELETE RESTRICT,
    CONSTRAINT fk_sections_docente   FOREIGN KEY (id_docente)   REFERENCES teachers(id)        ON DELETE SET NULL,
    CONSTRAINT fk_sections_estado    FOREIGN KEY (id_estado)    REFERENCES estado_seccion(id)  ON DELETE RESTRICT,
    CONSTRAINT chk_fechas_seccion    CHECK (fecha_inicio < fecha_fin),
    CONSTRAINT chk_cupo_no_negativo  CHECK (cupo_actual >= 0 AND cupo_actual <= cupo_maximo)
);

-- =============================================================================
-- 6. TABLA DE MATRÍCULAS
-- =============================================================================

CREATE TABLE IF NOT EXISTS enrollments (
    id              SERIAL PRIMARY KEY,
    student_id      INTEGER NOT NULL,
    section_id      INTEGER NOT NULL,
    id_estado       SMALLINT NOT NULL DEFAULT 1,    -- PENDIENTE
    fecha_matricula DATE NOT NULL DEFAULT CURRENT_DATE,
    monto_total     DECIMAL(10,2) NOT NULL,         -- copia del precio al momento de matricular
    descuento       DECIMAL(10,2) DEFAULT 0,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_enroll_student  FOREIGN KEY (student_id)  REFERENCES students(id)          ON DELETE RESTRICT,
    CONSTRAINT fk_enroll_section  FOREIGN KEY (section_id)  REFERENCES sections(id)          ON DELETE RESTRICT,
    CONSTRAINT fk_enroll_estado   FOREIGN KEY (id_estado)   REFERENCES estado_matricula(id)  ON DELETE RESTRICT,
    CONSTRAINT chk_montos_no_neg  CHECK (monto_total >= 0 AND descuento >= 0),
    -- Un mismo estudiante no puede matricularse 2 veces en la misma sección
    CONSTRAINT uq_enrollment      UNIQUE (student_id, section_id)
);

-- =============================================================================
-- 7. TABLA DE ASISTENCIAS
-- =============================================================================

CREATE TABLE IF NOT EXISTS attendance (
    id              SERIAL PRIMARY KEY,
    enrollment_id   INTEGER NOT NULL,
    fecha           DATE    NOT NULL,
    asistio         BOOLEAN NOT NULL DEFAULT FALSE,
    nota_clase      DECIMAL(4,2),                    -- nota opcional (0.00 a 20.00)
    observaciones   TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_attendance_enroll
        FOREIGN KEY (enrollment_id)
        REFERENCES enrollments(id) ON DELETE CASCADE,
    CONSTRAINT chk_nota CHECK (nota_clase IS NULL OR (nota_clase >= 0 AND nota_clase <= 20))
);

-- =============================================================================
-- 8. FUNCIÓN + TRIGGERS: autoupdate de updated_at
-- =============================================================================

CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_students_updated         ON students;
DROP TRIGGER IF EXISTS trg_teachers_updated         ON teachers;
DROP TRIGGER IF EXISTS trg_courses_updated          ON courses;
DROP TRIGGER IF EXISTS trg_sections_updated         ON sections;
DROP TRIGGER IF EXISTS trg_enrollments_updated      ON enrollments;
DROP TRIGGER IF EXISTS trg_tipo_documento_updated   ON tipo_documento;
DROP TRIGGER IF EXISTS trg_idioma_updated           ON idioma;
DROP TRIGGER IF EXISTS trg_nivel_updated            ON nivel;
DROP TRIGGER IF EXISTS trg_estado_matricula_updated ON estado_matricula;

CREATE TRIGGER trg_students_updated          BEFORE UPDATE ON students          FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_teachers_updated          BEFORE UPDATE ON teachers          FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_courses_updated           BEFORE UPDATE ON courses           FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_sections_updated          BEFORE UPDATE ON sections          FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_enrollments_updated       BEFORE UPDATE ON enrollments       FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_tipo_documento_updated    BEFORE UPDATE ON tipo_documento    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_idioma_updated            BEFORE UPDATE ON idioma            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_nivel_updated             BEFORE UPDATE ON nivel             FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_estado_matricula_updated  BEFORE UPDATE ON estado_matricula  FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
