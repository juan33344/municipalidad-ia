```sql
USE municipalidad_ia;

-- =========================================
-- USUARIOS DE PRUEBA
-- =========================================

INSERT INTO usuarios_login (nombre, email, password, rol)
VALUES
('Admin Municipalidad', 'admin@yau.gob.pe', 'pbkdf2:sha256:1000000$Q3xv3xFkh4vfyY0C$ac678236f0f65a308814fe42f98bdedf9e4821a105d824da510663e6435f6bd8', 'admin'),
('Operador Yau', 'operador@yau.gob.pe', 'pbkdf2:sha256:1000000$96q4vAncMexueccQ$d2ef8af1081b3e802709205bd2d43ef6b4b77a546617882090cb49046f538bb0', 'operador'),
('Ciudadano Yau', 'ciudadano@yau.gob.pe', 'pbkdf2:sha256:1000000$svGIaSrkYykBjqm1$502f721966ed93708f634f809ea9841d34850c1384a6f07a9ccaee95ada832d0', 'ciudadano');

-- =========================================
-- TRÁMITES DE PRUEBA
-- =========================================

INSERT INTO tramites (
    usuario_id,
    tipo_tramite,
    descripcion,
    prioridad_id,
    estado_id,
    tiempo_estimado,
    observaciones,
    fecha_registro
)
VALUES
(3, 'Licencia de Funcionamiento', 'Solicitud para apertura de nuevo negocio', 1, 1, 5, 'Documentos completos', CURRENT_TIMESTAMP),
(3, 'Reclamo Administrativo', 'Demora en atención por papeleo', 2, 2, 3, 'En revisión por el operador', CURRENT_TIMESTAMP),
(2, 'Permiso Municipal', 'Gestión de permiso rápido', 2, 3, 4, 'Aprobado por la oficina', CURRENT_TIMESTAMP),
(3, 'Licencia de Construcción', 'Trámite muy retrasado', 1, 2, 2, 'Pendiente de firma', '2026-05-15 10:00:00');

-- =========================================
-- CONSULTAS DE PRUEBA
-- =========================================

SELECT * FROM usuarios_login;
SELECT * FROM tramites;
```
