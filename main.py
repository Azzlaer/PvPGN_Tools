import configparser
import re
import time
import requests
import logging
import os
import sys
import threading
from datetime import datetime
import io

# 🔧 Forzar salida estándar a UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.detach(), encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.detach(), encoding='utf-8', errors='replace')

try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, messagebox
    TK_AVAILABLE = True
except Exception:
    TK_AVAILABLE = False

try:
    import mysql.connector
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    logging.warning("⚠️ El módulo 'mysql.connector' no está instalado. Instálalo con: pip install mysql-connector-python")


class LogMonitor:
    def __init__(self, config_path='config.ini', gui_output=None):
        import sys

        # 🔍 Detectar correctamente la carpeta base
        if getattr(sys, 'frozen', False):
            # Si es un ejecutable (.exe), obtener el directorio desde donde fue ejecutado
            base_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            # Si es un script .py
            base_dir = os.path.dirname(os.path.abspath(__file__))

        # Si PHP lo ejecuta desde otro directorio, usar el working dir real
        cwd = os.getcwd()
        if os.path.exists(os.path.join(cwd, 'config.ini')):
            base_dir = cwd  # prioriza el directorio actual de ejecución

        self.base_dir = base_dir
        self.config_path = os.path.join(base_dir, 'config.ini')
        self.gui_output = gui_output
        self.running = False
        self.thread = None
        self.active_games = {}

        # 🧩 Cargar configuración
        self._load_config()
        self._setup_logging()
        self._gui_log("🔍 Ejecutando auto-test inicial...\n")
        self.run_self_test()

        # 🗄️ Conexión a MySQL si está habilitado
        if self.use_mysql and MYSQL_AVAILABLE:
            self._connect_mysql()
        else:
            self.db = None
            self.cursor = None
            if self.use_mysql:
                logging.warning("⚠️ MySQL activado pero el módulo no está instalado.")



    # ---------------- CONFIGURACIÓN ---------------- #
    def _load_config(self):
        config = configparser.ConfigParser()
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"No se encontró {self.config_path}")

        config.read(self.config_path, encoding="utf-8")
        default = config["DEFAULT"]

        self.webhook_url = default.get("discord", "").strip()
        self.log_path = default.get("log_path", "").strip()
        self.message_join = default.get("messagetojoin", "🟢 {user} se ha conectado.")
        self.message_leave = default.get("messagetoleave", "🔴 {user} se ha desconectado.")
        self.message_create = default.get("messagetocreate", "🎮 Partida creada: {game}")
        self.message_joinedgame = default.get("messagetojoinedgame", "🕹️ {user} ha entrado a la partida {game}")
        self.message_gameend = default.get("messagetogameend", "💀 {user} ha cerrado la partida {game}")
        self.message_gamedestroy = default.get("messagetogamedestroy", "⚠️ La partida {game} ha sido eliminada automáticamente")

        self.filter_ban = [u.strip() for u in default.get("filterban", "").split(",") if u.strip()]
        self.show_time = default.getboolean("show_time", True)
        self.auto_reconnect = default.getboolean("auto_reconnect", False)
        self.save_local_log = default.getboolean("save_local_log", True)
        self.run_mode = default.get("run_mode", "terminal").lower()

        # --- MySQL ---
        self.use_mysql = default.getboolean("use_mysql", False)
        self.mysql_host = default.get("mysql_host", "127.0.0.1")
        self.mysql_user = default.get("mysql_user", "root")
        self.mysql_pass = default.get("mysql_pass", "")
        self.mysql_db = default.get("mysql_db", "")
        self.mysql_prefix = default.get("mysql_prefix", "pvpgn_")

    def _setup_logging(self):
        handlers = [logging.StreamHandler()]
        if self.save_local_log:
            log_file = os.path.join(self.base_dir, "monitor.log")
            handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
        logging.basicConfig(level=logging.INFO,
                            format='[%(asctime)s] %(levelname)s: %(message)s',
                            handlers=handlers)

    # ---------------- AUTO TEST ---------------- #
    def run_self_test(self):
        ok = True

        # 1️⃣ Verificar log
        if os.path.exists(self.log_path):
            self._gui_log(f"🟢 Log encontrado: {self.log_path}")
        else:
            self._gui_log(f"🔴 Log no encontrado: {self.log_path}")
            ok = False

        # 2️⃣ Verificar webhook
        if self.webhook_url:
            try:
                res = requests.post(self.webhook_url, json={"content": "🧩 Test de conexión exitoso (PvPGN Log Monitor)"}, timeout=5)
                if res.status_code == 204:
                    self._gui_log("🟢 Webhook de Discord verificado correctamente.")
                else:
                    self._gui_log(f"🔴 Webhook respondió con error HTTP {res.status_code}.")
                    ok = False
            except Exception as e:
                self._gui_log(f"🔴 Error al conectar con Discord: {e}")
                ok = False
        else:
            self._gui_log("🔴 No hay webhook configurado.")
            ok = False

        # 3️⃣ Verificar MySQL
        if self.use_mysql:
            if not MYSQL_AVAILABLE:
                self._gui_log("⚠️ MySQL habilitado, pero el módulo no está instalado.")
                ok = False
            else:
                try:
                    test = mysql.connector.connect(
                        host=self.mysql_host,
                        user=self.mysql_user,
                        password=self.mysql_pass,
                        database=self.mysql_db,
                        connection_timeout=5
                    )
                    test.close()
                    self._gui_log(f"🟢 Conexión MySQL exitosa a {self.mysql_host}/{self.mysql_db}")
                except Exception as e:
                    self._gui_log(f"🔴 Error conectando a MySQL: {e}")
                    ok = False
        else:
            self._gui_log("⚪ MySQL deshabilitado en config.ini")

        if ok:
            self._gui_log("\n✅ Todas las comprobaciones pasaron correctamente.\n")
        else:
            self._gui_log("\n⚠️ Algunas comprobaciones fallaron. Revisa los mensajes arriba.\n")

    # ---------------- CONEXIÓN MYSQL ---------------- #
    def _connect_mysql(self):
        try:
            self.db = mysql.connector.connect(
                host=self.mysql_host,
                user=self.mysql_user,
                password=self.mysql_pass,
                database=self.mysql_db,
                autocommit=True
            )
            self.cursor = self.db.cursor(dictionary=True)
            logging.info("✅ Conexión MySQL establecida correctamente.")
        except Exception as e:
            self.db = None
            self.cursor = None
            logging.error(f"❌ Error conectando a MySQL: {e}")

    # ---------------- MONITOREO ---------------- #
    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        self._gui_log("✅ Monitoreo iniciado...")

    def stop(self):
        self.running = False
        self._gui_log("🛑 Monitoreo detenido.")

    def _monitor_loop(self):
        try:
            with open(self.log_path, "r", encoding="utf-8") as file:
                file.seek(0, os.SEEK_END)
                self._gui_log("👀 Monitoreando eventos relevantes...\n")
                while self.running:
                    line = file.readline()
                    if not line:
                        time.sleep(0.3)
                        continue
                    self._process_line(line.strip())
        except Exception as e:
            self._gui_log(f"❌ Error monitoreando: {e}")
            logging.exception(e)
            self.running = False

    # ---------------- PROCESAR LÍNEAS ---------------- #
    def _process_line(self, line):
        # Aquí puedes insertar la lógica para detectar eventos relevantes en el log
        # Ejemplo simple:
        if "client connected" in line.lower():
            user = re.search(r'\[(.*?)\]', line)
            user = user.group(1) if user else "Desconocido"
            msg = self.message_join.format(user=user)
            self._send_discord(msg)
        elif "client disconnected" in line.lower():
            user = re.search(r'\[(.*?)\]', line)
            user = user.group(1) if user else "Desconocido"
            msg = self.message_leave.format(user=user)
            self._send_discord(msg)
        # Aquí puedes seguir añadiendo detección de partidas, etc.

    # ---------------- AUXILIARES ---------------- #
    def _send_discord(self, msg):
        retries = 3 if self.auto_reconnect else 1
        for i in range(retries):
            try:
                res = requests.post(self.webhook_url, json={"content": msg}, timeout=5)
                if res.status_code == 204:
                    logging.info(f"Mensaje enviado: {msg}")
                    return
                else:
                    logging.warning(f"Error HTTP {res.status_code}")
            except requests.RequestException as e:
                logging.error(f"Error al enviar: {e}")
            if i < retries - 1:
                time.sleep(2)
                logging.info("Reintentando envío...")
        logging.error("Fallo tras múltiples intentos.")

    def _gui_log(self, txt):
        print(txt)
        if self.gui_output:
            try:
                self.gui_output.configure(state="normal")
                self.gui_output.insert(tk.END, txt + "\n")
                self.gui_output.configure(state="disabled")
                self.gui_output.yview(tk.END)
            except Exception:
                pass


# ------------------- GUI ------------------- #
class LogMonitorGUI:
    def __init__(self, monitor: LogMonitor):
        if not TK_AVAILABLE:
            raise RuntimeError("Tkinter no disponible. Usa run_mode=terminal.")
        self.monitor = monitor
        self.root = tk.Tk()
        self.root.title("PvPGN Log Monitor")
        self.root.geometry("800x560")
        self.root.configure(bg="#1e1e1e")

        ttk.Label(self.root, text="Monitoreo de PvPGN Log", font=("Segoe UI", 14, "bold"),
                  background="#1e1e1e", foreground="white").pack(pady=10)

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(pady=5)
        ttk.Button(btn_frame, text="Iniciar monitoreo", command=self.start_monitor).pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Detener", command=self.stop_monitor).pack(side="left", padx=10)

        self.output = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, width=90, height=22,
                                                bg="#252526", fg="white", font=("Consolas", 10))
        self.output.pack(padx=10, pady=10)
        self.output.insert(tk.END, "Cargando configuración...\n")
        self.output.configure(state="disabled")

        self.monitor.gui_output = self.output
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def start_monitor(self):
        self.monitor.start()

    def stop_monitor(self):
        self.monitor.stop()

    def on_close(self):
        self.monitor.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ------------------- MAIN ------------------- #
def main():
    monitor = LogMonitor()
    mode = monitor.run_mode

    if mode == "terminal":
        print("🖥️ Modo terminal activado")
        monitor.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Monitoreo detenido por el usuario.")
            monitor.stop()

    elif mode == "gui":
        print("🪟 Iniciando interfaz gráfica...")
        app = LogMonitorGUI(monitor)
        app.run()

    elif mode == "daemon":
        print("⚙️ Modo daemon ejecutándose en segundo plano")
        monitor.start()
        while True:
            time.sleep(1)
    else:
        print(f"❌ Modo '{mode}' no reconocido. Usa: terminal / gui / daemon")


if __name__ == "__main__":
    main()
