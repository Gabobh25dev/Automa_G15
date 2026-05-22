-- =============================================================================
-- Índices para optimizar consultas frecuentes
-- =============================================================================

-- Búsqueda de estudiante por WhatsApp (uso muy frecuente)
CREATE INDEX IF NOT EXISTS idx_students_whatsapp ON students(whatsapp_number);
CREATE INDEX IF NOT EXISTS idx_students_doc      ON students(doc_identidad);

-- Búsqueda de secciones por estado y fechas
CREATE INDEX IF NOT EXISTS idx_sections_estado    ON sections(id_estado);
CREATE INDEX IF NOT EXISTS idx_sections_curso     ON sections(id_curso);
CREATE INDEX IF NOT EXISTS idx_sections_fechas    ON sections(fecha_inicio, fecha_fin);

-- Matrículas por estudiante y por sección
CREATE INDEX IF NOT EXISTS idx_enroll_student     ON enrollments(student_id);
CREATE INDEX IF NOT EXISTS idx_enroll_section     ON enrollments(section_id);
CREATE INDEX IF NOT EXISTS idx_enroll_estado      ON enrollments(id_estado);

-- Cursos por idioma y nivel
CREATE INDEX IF NOT EXISTS idx_courses_idioma     ON courses(id_idioma);
CREATE INDEX IF NOT EXISTS idx_courses_nivel      ON courses(id_nivel);

-- Asistencias por matrícula
CREATE INDEX IF NOT EXISTS idx_attendance_enroll  ON attendance(enrollment_id);
CREATE INDEX IF NOT EXISTS idx_attendance_fecha   ON attendance(fecha);
