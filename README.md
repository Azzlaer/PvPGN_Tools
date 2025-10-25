# 🧩 PvPGN Log Monitor

## 📖 Descripción
**PvPGN Log Monitor** es una herramienta desarrollada en **Python** que supervisa el archivo `bnetd.log` de un servidor **PvPGN**.  
Permite enviar notificaciones automáticas a **Discord** y registrar los eventos más importantes en una base de datos **MySQL**.

---

## ⚙️ Funciones principales
- ✅ Detecta jugadores que **entran o salen** del servidor.
- 🎮 Registra partidas **creadas, unidas, cerradas o eliminadas**.
- 📡 Envía notificaciones automáticas a **Discord** mediante un webhook.
- 🧠 Guarda los registros en una **base de datos MySQL** (opcional).
- 💾 Permite elegir el modo de ejecución: **terminal**, **daemon** o **GUI**.

---

## 🧾 Requisitos
- Python **3.9+**
- Librerías requeridas:
  ```bash
  pip install requests mysql-connector-python
  ```

- En Windows se recomienda instalar también:
  ```bash
  pip install tk
  ```

---

## 📁 Archivos incluidos
| Archivo | Descripción |
|----------|--------------|
| `log_monitor.py` | Script principal |
| `config.ini` | Archivo de configuración |
| `leeame.txt` | Manual de uso (guía detallada) |
| `monitor.log` | Registro interno generado automáticamente |

---

## ⚙️ Configuración (`config.ini`)
El archivo `config.ini` controla todos los parámetros del programa.

Ejemplo:

```ini
[DEFAULT]
discord = https://discord.com/api/webhooks/XXXXXXXX
log_path = D:/Servidores/pvpgnem/var/bnetd.log

messagetojoin = ✅ {user} ha entrado al servidor
messagetoleave = ❌ {user} ha salido del servidor
messagetocreate = 🎮 Partida creada: "{game}"

filterban = admin, system
show_time = true
auto_reconnect = true
save_local_log = true
run_mode = gui

use_mysql = true
mysql_host = 127.0.0.1
mysql_user = root
mysql_pass = 1234
mysql_db = d2revenge
mysql_prefix = pvpgn_
```

---

## 🖥️ Modos de ejecución
| Modo | Descripción |
|------|--------------|
| `gui` | Abre una interfaz gráfica con botones y registro de actividad. |
| `terminal` | Ejecuta el monitor desde la consola. |
| `daemon` | Ejecuta el monitor en segundo plano (modo servicio). |

Ejemplo en consola:
```bash
python log_monitor.py
```

---

## 🧪 Prueba automática
Al iniciar, el script realiza una verificación automática:
- 🔍 Comprueba si el **archivo log** existe.
- 🌐 Testea el **webhook de Discord**.
- 🛢️ Verifica la **conexión a MySQL** (si está activada).

Si todo está bien, mostrará:
```
✅ Todas las comprobaciones pasaron correctamente.
```

---

## 🧱 Estructura MySQL
Ejecuta estas consultas para crear las tablas requeridas:

```sql
CREATE TABLE `pvpgn_games` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `game_name` VARCHAR(128) NOT NULL,
  `creator_user` VARCHAR(64) DEFAULT NULL,
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `duration_seconds` INT DEFAULT 0,
  `status` ENUM('active', 'closed', 'destroyed') DEFAULT 'active',
  PRIMARY KEY (`id`),
  KEY `idx_game_name` (`game_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `pvpgn_players` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `game_name` VARCHAR(128) NOT NULL,
  `player_name` VARCHAR(64) NOT NULL,
  `join_time` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_player_game` (`game_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

---

## 🔒 Recomendaciones
- No compartas tu **webhook** públicamente.  
- Usa un usuario MySQL con permisos limitados.  
- Si PvPGN está en otra máquina, asegúrate de que el log sea accesible desde la ruta indicada.  

---

## 🧠 Licencia
Este proyecto es **de uso libre y educativo**.  
Puedes modificarlo y adaptarlo según tus necesidades.
