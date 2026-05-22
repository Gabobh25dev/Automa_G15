-- =============================================================================
-- DATOS FIJOS (catálogos) — sin esto el sistema no funciona correctamente
-- =============================================================================

-- Tipos de documento
INSERT INTO tipo_documento (codigo, nombre, descripcion)
    VALUES
        ('DNI',       'DNI',                     'Documento Nacional de Identificación'),
        ('CE',        'Carnet de Extranjería',   'Documento de identidad para extranjeros en Perú'),
        ('PASSPORT',  'Pasaporte',               'Pasaporte válido internacionalmente'),
        ('OTRO',      'Otro',                    'Otro documento de identidad válido')
    ON CONFLICT (codigo) DO NOTHING;

-- Idiomas ofertados por el centro
INSERT INTO idioma (codigo, nombre, descripcion)
    VALUES
        ('ENG', 'Inglés',     'Curso de inglés general — Marco MCER'),
        ('FRA', 'Francés',    'Curso de francés general — Marco MCER'),
        ('POR', 'Portugués',  'Curso de portugués brasilero'),
        ('JPN', 'Japonés',    'Curso de japonés — Niveles JLPT'),
        ('ITA', 'Italiano',   'Curso de italiano — Marco MCER'),
        ('CHI', 'Chino Mandarín', 'Curso de chino mandarín — HSK')
    ON CONFLICT (codigo) DO NOTHING;

-- Niveles MCER + niveles iniciales
INSERT INTO nivel (codigo, nombre, descripcion, orden)
    VALUES
        ('A1',  'A1 — Principiante',     'Comprende y usa expresiones cotidianas y frases sencillas',    1),
        ('A2',  'A2 — Elemental',        'Comprende frases y expresiones de uso frecuente',              2),
        ('B1',  'B1 — Intermedio',       'Comprende los puntos principales de textos claros',            3),
        ('B2',  'B2 — Intermedio Alto',  'Comprende textos complejos sobre temas concretos y abstractos', 4),
        ('C1',  'C1 — Avanzado',         'Comprende textos largos y exigentes, se expresa con fluidez', 5),
        ('C2',  'C2 — Maestría',         'Comprende prácticamente todo, se expresa con precisión',       6)
    ON CONFLICT (codigo) DO NOTHING;

-- Modalidades
INSERT INTO modalidad (codigo, nombre, descripcion)
    VALUES
        ('PRESENCIAL', 'Presencial', 'Clases en aula física del centro'),
        ('VIRTUAL',    'Virtual',    'Clases en vivo vía videoconferencia (Zoom/Meet)'),
        ('HIBRIDA',    'Híbrida',    'Mezcla de sesiones presenciales y virtuales')
    ON CONFLICT (codigo) DO NOTHING;

-- Estados de sección
INSERT INTO estado_seccion (codigo, nombre, descripcion, orden)
    VALUES
        ('ABIERTA',    'Abierta',     'Sección abierta con cupos disponibles',         1),
        ('CUPO_LLENO', 'Cupo lleno',  'Sección sin cupos disponibles',                 2),
        ('EN_CURSO',   'En curso',    'Sección ya inició clases',                      3),
        ('FINALIZADA', 'Finalizada',  'Sección ya terminó',                            4),
        ('SUSPENDIDA', 'Suspendida',  'Sección suspendida temporalmente',              5),
        ('CANCELADA',  'Cancelada',   'Sección cancelada por el centro',               0)
    ON CONFLICT (codigo) DO NOTHING;

-- Estados de matrícula
INSERT INTO estado_matricula (codigo, nombre, descripcion, orden)
    VALUES
        ('PENDIENTE',  'Pendiente',   'Matrícula registrada, pendiente de confirmar pago', 1),
        ('CONFIRMADA', 'Confirmada',  'Pago aprobado, matrícula confirmada',                2),
        ('EN_CURSO',   'En curso',    'El estudiante ya inició clases',                     3),
        ('COMPLETADA', 'Completada',  'El estudiante completó el curso',                    4),
        ('RETIRADA',   'Retirada',    'El estudiante se retiró antes del final',            5),
        ('CANCELADA',  'Cancelada',   'Matrícula anulada por estudiante o staff',           0)
    ON CONFLICT (codigo) DO NOTHING;

-- =============================================================================
-- DATOS DE EJEMPLO (catálogo inicial de cursos / secciones / docentes)
-- Permite probar la app sin necesidad de un panel admin externo.
-- =============================================================================

-- Docentes
INSERT INTO teachers (name, doc_identidad, email, telefono)
    VALUES
        ('María Castillo',   '74125896', 'mcastillo@centroidiomas.pe', '+51999111222'),
        ('John Smith',       '11122233', 'jsmith@centroidiomas.pe',    '+51999111223'),
        ('Sophie Laurent',   '22233344', 'slaurent@centroidiomas.pe',  '+51999111224'),
        ('Hiroshi Tanaka',   '33344455', 'htanaka@centroidiomas.pe',   '+51999111225')
    ON CONFLICT DO NOTHING;

-- Cursos (idioma + nivel)
INSERT INTO courses (codigo, nombre, id_idioma, id_nivel, descripcion, duracion_horas, precio_base)
    VALUES
        ('ENG-A1', 'Inglés A1 — Principiante', (SELECT id FROM idioma WHERE codigo='ENG'), (SELECT id FROM nivel WHERE codigo='A1'), 'Curso introductorio de inglés',  60,  450.00),
        ('ENG-A2', 'Inglés A2 — Elemental',    (SELECT id FROM idioma WHERE codigo='ENG'), (SELECT id FROM nivel WHERE codigo='A2'), 'Curso elemental de inglés',      60,  450.00),
        ('ENG-B1', 'Inglés B1 — Intermedio',   (SELECT id FROM idioma WHERE codigo='ENG'), (SELECT id FROM nivel WHERE codigo='B1'), 'Curso intermedio de inglés',     60,  500.00),
        ('ENG-B2', 'Inglés B2 — Int. Alto',    (SELECT id FROM idioma WHERE codigo='ENG'), (SELECT id FROM nivel WHERE codigo='B2'), 'Curso intermedio alto de inglés',60,  550.00),
        ('FRA-A1', 'Francés A1 — Principiante',(SELECT id FROM idioma WHERE codigo='FRA'), (SELECT id FROM nivel WHERE codigo='A1'), 'Curso introductorio de francés', 60,  480.00),
        ('FRA-B1', 'Francés B1 — Intermedio',  (SELECT id FROM idioma WHERE codigo='FRA'), (SELECT id FROM nivel WHERE codigo='B1'), 'Curso intermedio de francés',    60,  530.00),
        ('POR-A1', 'Portugués A1 — Principiante',(SELECT id FROM idioma WHERE codigo='POR'),(SELECT id FROM nivel WHERE codigo='A1'),'Curso introductorio de portugués',60, 420.00),
        ('JPN-A1', 'Japonés A1 — Principiante',(SELECT id FROM idioma WHERE codigo='JPN'), (SELECT id FROM nivel WHERE codigo='A1'), 'Curso introductorio de japonés', 60,  520.00),
        ('ITA-A1', 'Italiano A1 — Principiante',(SELECT id FROM idioma WHERE codigo='ITA'),(SELECT id FROM nivel WHERE codigo='A1'),'Curso introductorio de italiano',60,  470.00)
    ON CONFLICT (codigo) DO NOTHING;

-- Secciones (grupos concretos con horario y docente)
INSERT INTO sections (codigo, id_curso, id_modalidad, id_docente, id_estado, cupo_maximo, cupo_actual, horario, fecha_inicio, fecha_fin)
    VALUES
        ('ENG-A1-2026-1-MAR', (SELECT id FROM courses WHERE codigo='ENG-A1'),
            (SELECT id FROM modalidad WHERE codigo='PRESENCIAL'),
            (SELECT id FROM teachers  WHERE name='John Smith'),
            (SELECT id FROM estado_seccion WHERE codigo='ABIERTA'),
            20, 0, 'Lun-Mié-Vie 18:00-20:00', '2026-06-02', '2026-08-29'),

        ('ENG-A1-2026-1-VIR', (SELECT id FROM courses WHERE codigo='ENG-A1'),
            (SELECT id FROM modalidad WHERE codigo='VIRTUAL'),
            (SELECT id FROM teachers  WHERE name='John Smith'),
            (SELECT id FROM estado_seccion WHERE codigo='ABIERTA'),
            25, 0, 'Mar-Jue 19:00-21:00', '2026-06-02', '2026-08-29'),

        ('ENG-B1-2026-1-MAR', (SELECT id FROM courses WHERE codigo='ENG-B1'),
            (SELECT id FROM modalidad WHERE codigo='PRESENCIAL'),
            (SELECT id FROM teachers  WHERE name='María Castillo'),
            (SELECT id FROM estado_seccion WHERE codigo='ABIERTA'),
            20, 0, 'Lun-Mié-Vie 20:00-22:00', '2026-06-02', '2026-08-29'),

        ('FRA-A1-2026-1-MAR', (SELECT id FROM courses WHERE codigo='FRA-A1'),
            (SELECT id FROM modalidad WHERE codigo='PRESENCIAL'),
            (SELECT id FROM teachers  WHERE name='Sophie Laurent'),
            (SELECT id FROM estado_seccion WHERE codigo='ABIERTA'),
            20, 0, 'Sáb 09:00-13:00', '2026-06-06', '2026-09-12'),

        ('JPN-A1-2026-1-VIR', (SELECT id FROM courses WHERE codigo='JPN-A1'),
            (SELECT id FROM modalidad WHERE codigo='VIRTUAL'),
            (SELECT id FROM teachers  WHERE name='Hiroshi Tanaka'),
            (SELECT id FROM estado_seccion WHERE codigo='ABIERTA'),
            15, 0, 'Sáb 14:00-18:00', '2026-06-06', '2026-09-12')
    ON CONFLICT (codigo) DO NOTHING;
