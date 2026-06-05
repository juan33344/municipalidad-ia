```sql
CREATE DATABASE IF NOT EXISTS municipalidad_ia;

USE municipalidad_ia;

-- =========================================
-- TABLA DE USUARIOS Y ROLES
-- =========================================

CREATE TABLE IF NOT EXISTS usuarios_login (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    rol ENUM('admin', 'operador', 'ciudadano') NOT NULL,
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================================
-- TABLA DE TRÁMITES
-- =========================================

CREATE TABLE IF NOT EXISTS tramites (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    tipo_tramite VARCHAR(150) NOT NULL,
    descripcion TEXT,
    prioridad_id TINYINT NOT NULL,
    estado_id TINYINT NOT NULL,
    tiempo_estimado INT NOT NULL,
    observaciones TEXT,
    archivo_url VARCHAR(255),
    acepta_privacidad BOOLEAN DEFAULT FALSE,
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios_login(id)
);

```
