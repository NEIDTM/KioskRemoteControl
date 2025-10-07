import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, simpledialog
import socket
import json
import os
import subprocess
import platform
from threading import Thread
import time

class MultiKioskClient:
    def __init__(self, root):
        self.root = root
        self.root.title("Multi-Kiosk Control Panel")
        self.root.geometry("1100x750")
        
        self.port = 9999
        self.password = "test"
        self.kiosks = {}
        self.all_processes = []
        self.search_results = []
        self.current_search_index = -1 
        
        self.create_widgets()
        self.load_kiosks()
    
    def create_widgets(self):
        top_frame = ttk.Frame(self.root)
        top_frame.pack(fill="x", padx=10, pady=5)
        
        kiosk_frame = ttk.LabelFrame(top_frame, text="Список киосков", padding=10)
        kiosk_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        tree_frame = ttk.Frame(kiosk_frame)
        tree_frame.pack(fill="both", expand=True)
        
        self.kiosk_tree = ttk.Treeview(tree_frame, 
                                       columns=("IP", "Name", "Status"),
                                       show="tree headings",
                                       selectmode="extended",
                                       height=6)
        
        self.kiosk_tree.heading("#0", text="☑")
        self.kiosk_tree.column("#0", width=30, stretch=False)
        self.kiosk_tree.heading("IP", text="IP адрес")
        self.kiosk_tree.column("IP", width=150)
        self.kiosk_tree.heading("Name", text="Название")
        self.kiosk_tree.column("Name", width=150)
        self.kiosk_tree.heading("Status", text="Статус")
        self.kiosk_tree.column("Status", width=100)
        
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.kiosk_tree.yview)
        self.kiosk_tree.configure(yscrollcommand=scroll.set)
        
        self.kiosk_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        
        self.kiosk_tree.bind('<<TreeviewSelect>>', lambda e: self.update_selected_count())
        
        btn_frame = ttk.Frame(kiosk_frame)
        btn_frame.pack(fill="x", pady=(5, 0))
        
        ttk.Button(btn_frame, text="Добавить", command=self.add_kiosk).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Изменить", command=self.edit_kiosk).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Удалить", command=self.remove_kiosk).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Проверить все", command=self.ping_all).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="Диагностика", command=self.diagnose_kiosk).pack(side="left", padx=2)
        
        settings_frame = ttk.LabelFrame(top_frame, text="Настройки", padding=10)
        settings_frame.pack(side="right", fill="y", padx=(5, 0))
        
        ttk.Label(settings_frame, text="Порт:").grid(row=0, column=0, sticky="w", pady=2)
        self.port_var = tk.StringVar(value=str(self.port))
        ttk.Entry(settings_frame, textvariable=self.port_var, width=10).grid(row=0, column=1, pady=2)
        
        ttk.Label(settings_frame, text="Пароль:").grid(row=1, column=0, sticky="w", pady=2)
        self.password_var = tk.StringVar(value=self.password)
        ttk.Entry(settings_frame, textvariable=self.password_var, show="*", width=20).grid(row=1, column=1, pady=2)
        
        ttk.Button(settings_frame, text="Сохранить", command=self.save_settings).grid(row=2, column=0, columnspan=2, pady=5)
        
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=5)

        proc_tab = ttk.Frame(notebook)
        notebook.add(proc_tab, text="Процессы")
        self.create_processes_tab(proc_tab)
        
        upload_tab = ttk.Frame(notebook)
        notebook.add(upload_tab, text="Загрузка файлов")
        self.create_upload_tab(upload_tab)
        
        sys_tab = ttk.Frame(notebook)
        notebook.add(sys_tab, text="Система")
        self.create_sysinfo_tab(sys_tab)
        
        log_frame = ttk.LabelFrame(self.root, text="Лог событий", padding=5)
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, wrap=tk.WORD)
        self.log_text.pack(fill="both", expand=True)
    
    def create_processes_tab(self, parent):
        select_frame = ttk.LabelFrame(parent, text="Выбор киосков", padding=5)
        select_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(select_frame, text="Выбрать все", command=self.select_all_kiosks).pack(side="left", padx=5)
        ttk.Button(select_frame, text="Снять выбор", command=self.deselect_all_kiosks).pack(side="left", padx=5)
        
        self.selected_label = ttk.Label(select_frame, text="Выбрано: 0 киосков")
        self.selected_label.pack(side="left", padx=10)
        
        action_frame = ttk.LabelFrame(parent, text="Массовые действия", padding=5)
        action_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(action_frame, text="Получить процессы", 
                   command=self.mass_get_processes).pack(side="left", padx=5)
        ttk.Button(action_frame, text="Завершить по имени", 
                   command=self.mass_kill_process).pack(side="left", padx=5)
        ttk.Button(action_frame, text="Завершить выбранные", 
                   command=self.kill_selected_processes).pack(side="left", padx=5)
        ttk.Button(action_frame, text="▶Запустить программу", 
                   command=self.mass_start_process).pack(side="left", padx=5)
        
        search_frame = ttk.Frame(parent)
        search_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(search_frame, text="🔍 Поиск:").pack(side="left", padx=5)
        
        self.search_var = tk.StringVar()
        
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=30)
        search_entry.pack(side="left", padx=5)
        
        search_entry.bind('<Return>', lambda e: self.find_next_process())
        
        ttk.Button(search_frame, text="Найти", 
                   command=self.find_next_process).pack(side="left", padx=2)
        
        ttk.Button(search_frame, text="Очистить", 
                   command=self.clear_search).pack(side="left", padx=2)
        
        self.search_status_label = ttk.Label(search_frame, text="")
        self.search_status_label.pack(side="left", padx=10)
        
        self.process_count_label = ttk.Label(search_frame, text="Процессов: 0")
        self.process_count_label.pack(side="left", padx=10)
        
        ttk.Label(search_frame, text="Enter или F3 - следующий", 
                  font=("Arial", 8), foreground="gray").pack(side="left", padx=5)
        
        self.search_results = []
        self.current_search_index = -1
        self.last_search_text = ""
        
        process_frame = ttk.LabelFrame(parent, text="Процессы", padding=5)
        process_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.all_processes = []
        
        self.process_tree = ttk.Treeview(process_frame,
                                         columns=("Kiosk", "PID", "Name", "User", "CPU%", "RAM%"),
                                         show="tree headings",
                                         selectmode="extended")
        
        self.process_tree.heading("#0", text="")
        self.process_tree.column("#0", width=0, stretch=False)
        self.process_tree.heading("Kiosk", text="Киоск")
        self.process_tree.column("Kiosk", width=120)
        self.process_tree.heading("PID", text="PID")
        self.process_tree.column("PID", width=70)
        self.process_tree.heading("Name", text="Процесс")
        self.process_tree.column("Name", width=200)
        self.process_tree.heading("User", text="Пользователь")
        self.process_tree.column("User", width=120)
        self.process_tree.heading("CPU%", text="CPU %")
        self.process_tree.column("CPU%", width=70)
        self.process_tree.heading("RAM%", text="RAM %")
        self.process_tree.column("RAM%", width=70)
        
        scroll = ttk.Scrollbar(process_frame, orient="vertical", command=self.process_tree.yview)
        self.process_tree.configure(yscrollcommand=scroll.set)
        
        self.process_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        
        for col in ("Kiosk", "PID", "Name", "User", "CPU%", "RAM%"):
            self.process_tree.heading(col, text=col, 
                                     command=lambda c=col: self.sort_processes(c))
        
        self.process_tree.bind('<Double-Button-1>', self.copy_process_name)
        
        self.process_context_menu = tk.Menu(self.process_tree, tearoff=0)
        self.process_context_menu.add_command(label="Завершить выбранные", 
                                              command=self.kill_selected_processes)
        self.process_context_menu.add_command(label="Копировать имя", 
                                              command=self.copy_process_name)
        self.process_context_menu.add_separator()
        self.process_context_menu.add_command(label="Обновить список", 
                                              command=self.mass_get_processes)
        
        self.process_tree.bind('<Button-3>', self.show_process_context_menu)
        
        parent.bind('<F3>', lambda e: self.find_next_process())
        parent.bind('<Control-f>', lambda e: search_entry.focus())
    
    def create_upload_tab(self, parent):
        ttk.Label(parent, text="Массовая загрузка файла на выбранные киоски", 
                  font=("Arial", 11, "bold")).pack(pady=10)
        
        file_frame = ttk.Frame(parent)
        file_frame.pack(fill="x", padx=20, pady=10)
        
        self.file_path = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_path, state="readonly").pack(side="left", fill="x", expand=True, padx=5)
        ttk.Button(file_frame, text="Выбрать файл", command=self.select_file).pack(side="right", padx=5)
        
        dest_frame = ttk.LabelFrame(parent, text="Путь на киосках", padding=10)
        dest_frame.pack(fill="x", padx=20, pady=10)
        
        self.dest_path = tk.StringVar(value="C:/KioskFiles")
        ttk.Entry(dest_frame, textvariable=self.dest_path).pack(fill="x")
        
        ttk.Button(parent, text="Загрузить на все выбранные киоски", 
                   command=self.mass_upload_file).pack(pady=20)
        
        progress_frame = ttk.Frame(parent)
        progress_frame.pack(fill="x", padx=20, pady=5)
        
        self.upload_status = ttk.Label(progress_frame, text="Готов к загрузке")
        self.upload_status.pack()
    
    def create_sysinfo_tab(self, parent):
        ttk.Button(parent, text="Получить информацию от всех выбранных", 
                   command=self.mass_get_sysinfo).pack(pady=10)
        
        self.sysinfo_text = scrolledtext.ScrolledText(parent, height=25, wrap=tk.WORD)
        self.sysinfo_text.pack(fill="both", expand=True, padx=10, pady=10)
    
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def add_kiosk(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Добавить киоск")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="IP адрес:").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ip_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=ip_var, width=30).grid(row=0, column=1, padx=10, pady=10)
        
        ttk.Label(dialog, text="Название:").grid(row=1, column=0, sticky="w", padx=10, pady=10)
        name_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=name_var, width=30).grid(row=1, column=1, padx=10, pady=10)
        
        def save():
            ip = ip_var.get().strip()
            name = name_var.get().strip() or ip
            
            if not ip:
                messagebox.showwarning("Ошибка", "Введите IP адрес")
                return
            
            self.kiosks[ip] = {"name": name, "status": "Не проверен", "socket": None}
            self.update_kiosk_tree()
            self.save_kiosks()
            self.log(f"✓ Добавлен киоск: {name} ({ip})")
            dialog.destroy()
        
        ttk.Button(dialog, text="Добавить", command=save).grid(row=2, column=0, columnspan=2, pady=10)
    
    def edit_kiosk(self):
        selection = self.kiosk_tree.selection()
        if not selection:
            messagebox.showwarning("Предупреждение", "Выберите киоск")
            return
        
        item = self.kiosk_tree.item(selection[0])
        ip = item['values'][0]
        old_name = item['values'][1]
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Изменить киоск")
        dialog.geometry("400x100")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text=f"IP: {ip}").grid(row=0, column=0, columnspan=2, pady=10)
        
        ttk.Label(dialog, text="Название:").grid(row=1, column=0, sticky="w", padx=10, pady=10)
        name_var = tk.StringVar(value=old_name)
        ttk.Entry(dialog, textvariable=name_var, width=30).grid(row=1, column=1, padx=10, pady=10)
        
        def save():
            self.kiosks[ip]["name"] = name_var.get().strip()
            self.update_kiosk_tree()
            self.save_kiosks()
            self.log(f"✓ Изменен киоск: {ip}")
            dialog.destroy()
        
        ttk.Button(dialog, text="Сохранить", command=save).grid(row=2, column=0, columnspan=2, pady=10)
    
    def remove_kiosk(self):
        selection = self.kiosk_tree.selection()
        if not selection:
            messagebox.showwarning("Предупреждение", "Выберите киоск")
            return
        
        for item in selection:
            ip = self.kiosk_tree.item(item)['values'][0]
            name = self.kiosks[ip]["name"]
            
            if messagebox.askyesno("Подтверждение", f"Удалить киоск {name} ({ip})?"):
                del self.kiosks[ip]
                self.log(f"✗ Удален киоск: {name} ({ip})")
        
        self.update_kiosk_tree()
        self.save_kiosks()
    
    def update_kiosk_tree(self):
        for item in self.kiosk_tree.get_children():
            self.kiosk_tree.delete(item)
        
        for ip, data in self.kiosks.items():
            status_icon = "🟢" if data["status"] == "Онлайн" else "🔴" if data["status"] == "Офлайн" else "⚪"
            self.kiosk_tree.insert("", "end", values=(ip, data["name"], status_icon + " " + data["status"]))
    
    def select_all_kiosks(self):
        for item in self.kiosk_tree.get_children():
            self.kiosk_tree.selection_add(item)
        self.update_selected_count()
    
    def deselect_all_kiosks(self):
        self.kiosk_tree.selection_remove(self.kiosk_tree.selection())
        self.update_selected_count()
    
    def update_selected_count(self):
        count = len(self.kiosk_tree.selection())
        self.selected_label.config(text=f"Выбрано: {count} киосков")
    
    def get_selected_kiosks(self):
        selected = []
        for item in self.kiosk_tree.selection():
            ip = self.kiosk_tree.item(item)['values'][0]
            selected.append(ip)
        return selected
    
    def send_command(self, ip, command, receive_file=False):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            sock.connect((ip, int(self.port_var.get())))
            
            auth_prompt = sock.recv(1024)
            if b"PASSWORD" not in auth_prompt:
                sock.close()
                return {"error": f"Unexpected server response: {auth_prompt.decode()}"}
            
            sock.send(self.password_var.get().encode())
            response = sock.recv(1024).decode()
            
            if "OK" not in response:
                sock.close()
                return {"error": f"Auth failed: {response}"}
            
            sock.send(json.dumps(command).encode())
            
            if receive_file:
                return sock
            
            size_data = sock.recv(8)
            if not size_data or len(size_data) != 8:
                sock.close()
                return {"error": "Failed to receive response size"}
            
            response_size = int.from_bytes(size_data, 'big')
            
            response_data = b""
            while len(response_data) < response_size:
                chunk = sock.recv(min(8192, response_size - len(response_data)))
                if not chunk:
                    break
                response_data += chunk
            
            sock.close()
            
            return json.loads(response_data.decode())
            
        except socket.timeout:
            return {"error": "Connection timeout - server not responding"}
        except ConnectionRefusedError:
            return {"error": "Connection refused - server not running or port blocked"}
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON response: {e}"}
        except Exception as e:
            return {"error": f"Connection error: {str(e)}"}
    
    def ping_all(self):
        def ping_thread():
            self.log("Начинаю проверку киосков...")
            for ip in self.kiosks.keys():
                self.log(f"Проверка {self.kiosks[ip]['name']} ({ip})...")
                result = self.send_command(ip, {"type": "ping"})
                if result and result.get("status") == "success":
                    self.kiosks[ip]["status"] = "Онлайн"
                    self.log(f"  ✓ {self.kiosks[ip]['name']} - онлайн")
                else:
                    self.kiosks[ip]["status"] = "Офлайн"
                    error_msg = result.get("error", "Unknown") if result else "No response"
                    self.log(f"  ✗ {self.kiosks[ip]['name']} - офлайн ({error_msg})")
            
            self.update_kiosk_tree()
            self.log("✓ Проверка всех киосков завершена")
        
        Thread(target=ping_thread, daemon=True).start()
    
    def mass_get_processes(self):
        selected = self.get_selected_kiosks()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите киоски")
            return
        
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        
        self.all_processes = []
        self.search_results = []
        self.current_search_index = -1
        self.search_status_label.config(text="")
        
        def get_proc_thread():
            for ip in selected:
                self.log(f"Получение процессов с {self.kiosks[ip]['name']}...")
                result = self.send_command(ip, {"type": "get_processes"})
                
                if result and result.get("status") == "success":
                    for proc in result.get("processes", []):
                        item_id = self.process_tree.insert("", "end", values=(
                            self.kiosks[ip]["name"],
                            proc['pid'],
                            proc['name'],
                            proc['username'] or "N/A",
                            proc['cpu'],
                            proc['memory']
                        ))
                        
                        proc_data = {
                            'item_id': item_id,
                            'kiosk_name': self.kiosks[ip]["name"],
                            'kiosk_ip': ip,
                            'pid': proc['pid'],
                            'name': proc['name'],
                            'username': proc['username'] or "N/A",
                            'cpu': proc['cpu'],
                            'memory': proc['memory']
                        }
                        self.all_processes.append(proc_data)
                    
                    self.log(f"✓ {self.kiosks[ip]['name']}: {len(result.get('processes', []))} процессов")
            
            self.process_count_label.config(text=f"Процессов: {len(self.all_processes)}")
        
        Thread(target=get_proc_thread, daemon=True).start()
    
    def find_next_process(self):
        """Ищет и выделяет следующий процесс по поисковому запросу"""
        search_text = self.search_var.get().strip().lower()
        
        if not search_text:
            messagebox.showinfo("Поиск", "Введите текст для поиска")
            return
        
        if not hasattr(self, 'last_search_text') or self.last_search_text != search_text:
            self.search_results = []
            self.current_search_index = -1
            self.last_search_text = search_text
            
            for proc in self.all_processes:
                if (search_text in proc['name'].lower() or 
                    search_text in proc['kiosk_name'].lower() or 
                    search_text in proc['username'].lower()):
                    self.search_results.append(proc['item_id'])
            
            if not self.search_results:
                self.search_status_label.config(text="Не найдено", foreground="red")
                self.log(f"Поиск '{search_text}': не найдено")
                return
        
        self.current_search_index = (self.current_search_index + 1) % len(self.search_results)
        
        for item in self.process_tree.selection():
            self.process_tree.selection_remove(item)
        
        item_id = self.search_results[self.current_search_index]
        self.process_tree.selection_add(item_id)
        self.process_tree.focus(item_id)
        self.process_tree.see(item_id)
        
        status_text = f"✓ {self.current_search_index + 1} из {len(self.search_results)}"
        self.search_status_label.config(text=status_text, foreground="green")
        
        values = self.process_tree.item(item_id)['values']
        self.log(f"Найдено: {values[2]} на {values[0]} ({self.current_search_index + 1}/{len(self.search_results)})")
    
    def clear_search(self):
        """Очищает поиск"""
        self.search_var.set("")
        self.search_results = []
        self.current_search_index = -1
        self.last_search_text = ""
        self.search_status_label.config(text="")
        
        for item in self.process_tree.selection():
            self.process_tree.selection_remove(item)
    
    def filter_processes(self):
        """Устаревшая функция - больше не используется"""
        pass
    
    def sort_processes(self, col):
        """Сортирует процессы по выбранной колонке"""
        if not self.all_processes:
            return
        
        col_map = {
            "Kiosk": "kiosk_name",
            "PID": "pid",
            "Name": "name",
            "User": "username",
            "CPU%": "cpu",
            "RAM%": "memory"
        }
        
        sort_key = col_map.get(col)
        if not sort_key:
            return
        
        if not hasattr(self, 'sort_reverse'):
            self.sort_reverse = {}
        
        reverse = self.sort_reverse.get(col, False)
        self.sort_reverse[col] = not reverse
        
        self.all_processes.sort(key=lambda x: x[sort_key], reverse=reverse)
        
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        
        for proc in self.all_processes:
            item_id = self.process_tree.insert("", "end", values=(
                proc['kiosk_name'],
                proc['pid'],
                proc['name'],
                proc['username'],
                proc['cpu'],
                proc['memory']
            ))
            proc['item_id'] = item_id
        
        if hasattr(self, 'last_search_text') and self.last_search_text:
            search_text = self.last_search_text
            self.search_results = []
            for proc in self.all_processes:
                if (search_text in proc['name'].lower() or 
                    search_text in proc['kiosk_name'].lower() or 
                    search_text in proc['username'].lower()):
                    self.search_results.append(proc['item_id'])
            
            self.current_search_index = -1
            if self.search_results:
                self.search_status_label.config(
                    text=f"✓ Найдено: {len(self.search_results)}", 
                    foreground="green"
                )
        
        for column in ("Kiosk", "PID", "Name", "User", "CPU%", "RAM%"):
            if column == col:
                indicator = " ▼" if reverse else " ▲"
                self.process_tree.heading(column, text=column + indicator)
            else:
                self.process_tree.heading(column, text=column)
        
        self.log(f"Отсортировано по: {col} ({'убывание' if reverse else 'возрастание'})")
    
    def copy_process_name(self, event):
        """Копирует имя процесса в буфер обмена при двойном клике"""
        selection = self.process_tree.selection()
        if selection:
            item = self.process_tree.item(selection[0])
            process_name = item['values'][2]
            
            self.root.clipboard_clear()
            self.root.clipboard_append(process_name)
            self.log(f"📋 Скопировано: {process_name}")
    
    def show_process_context_menu(self, event):
        """Показывает контекстное меню для процессов"""
        item = self.process_tree.identify_row(event.y)
        if item:
            self.process_tree.selection_set(item)
            self.process_context_menu.post(event.x_root, event.y_root)
    
    def mass_kill_process(self):
        selected = self.get_selected_kiosks()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите киоски")
            return
        
        process_name = simpledialog.askstring("Завершить процесс", 
                                               "Введите имя процесса (например: chrome.exe):")
        if not process_name:
            return
        
        if not messagebox.askyesno("Подтверждение", 
                                    f"Завершить процесс '{process_name}' на {len(selected)} киосках?"):
            return
        
        def kill_thread():
            for ip in selected:
                self.log(f"Завершение '{process_name}' на {self.kiosks[ip]['name']}...")
                result = self.send_command(ip, {"type": "kill_process_by_name", "name": process_name})
                
                if result and result.get("status") == "success":
                    self.log(f"✓ {self.kiosks[ip]['name']}: завершено {result.get('killed', 0)} процессов")
                else:
                    self.log(f"✗ {self.kiosks[ip]['name']}: {result.get('error', 'Unknown error')}")
        
        Thread(target=kill_thread, daemon=True).start()
    
    def kill_selected_processes(self):
        """Завершает процессы, выбранные в таблице"""
        selection = self.process_tree.selection()
        if not selection:
            messagebox.showwarning("Предупреждение", "Выберите процессы в таблице")
            return
        
        processes_to_kill = []
        for item in selection:
            values = self.process_tree.item(item)['values']
            kiosk_name = values[0]
            pid = values[1]
            proc_name = values[2]
            
            kiosk_ip = None
            for ip, data in self.kiosks.items():
                if data['name'] == kiosk_name:
                    kiosk_ip = ip
                    break
            
            if kiosk_ip:
                processes_to_kill.append({
                    'ip': kiosk_ip,
                    'name': kiosk_name,
                    'pid': pid,
                    'proc_name': proc_name
                })
        
        if not processes_to_kill:
            return
        
        message = f"Завершить {len(processes_to_kill)} процесс(ов)?\n\n"
        for proc in processes_to_kill[:5]:
            message += f"• {proc['proc_name']} (PID: {proc['pid']}) на {proc['name']}\n"
        if len(processes_to_kill) > 5:
            message += f"... и еще {len(processes_to_kill) - 5}"
        
        if not messagebox.askyesno("Подтверждение", message):
            return
        
        def kill_thread():
            success = 0
            failed = 0
            
            for proc in processes_to_kill:
                self.log(f"Завершение {proc['proc_name']} (PID: {proc['pid']}) на {proc['name']}...")
                result = self.send_command(proc['ip'], {"type": "kill_process", "pid": proc['pid']})
                
                if result and result.get("status") == "success":
                    success += 1
                    self.log(f"  ✓ Завершен")
                else:
                    failed += 1
                    error = result.get('error', 'Unknown error') if result else 'No response'
                    self.log(f"  ✗ Ошибка: {error}")
            
            self.log(f"Готово: {success} успешно, {failed} ошибок")
            
            if success > 0:
                killed_pids = {(proc['ip'], proc['pid']) for proc in processes_to_kill}
                
                new_all_processes = []
                for proc in self.all_processes:
                    if (proc['kiosk_ip'], proc['pid']) in killed_pids:
                        try:
                            self.process_tree.delete(proc['item_id'])
                        except:
                            pass
                    else:
                        new_all_processes.append(proc)
                
                self.all_processes = new_all_processes
                self.process_count_label.config(text=f"Процессов: {len(self.all_processes)}")
                
                if hasattr(self, 'last_search_text') and self.last_search_text:
                    search_text = self.last_search_text
                    self.search_results = []
                    for proc in self.all_processes:
                        if (search_text in proc['name'].lower() or 
                            search_text in proc['kiosk_name'].lower() or 
                            search_text in proc['username'].lower()):
                            self.search_results.append(proc['item_id'])
                    
                    if self.search_results:
                        self.current_search_index = -1
                        self.search_status_label.config(
                            text=f"✓ Найдено: {len(self.search_results)}", 
                            foreground="green"
                        )
                    else:
                        self.search_status_label.config(text="❌ Не найдено", foreground="red")
        
        Thread(target=kill_thread, daemon=True).start()
    
    def mass_start_process(self):
        selected = self.get_selected_kiosks()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите киоски")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Запустить программу")
        dialog.geometry("500x150")
        
        ttk.Label(dialog, text="Путь к программе на киосках:").pack(pady=5)
        path_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=path_var, width=60).pack(pady=5, padx=10)
        
        ttk.Label(dialog, text="Аргументы:").pack(pady=5)
        args_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=args_var, width=60).pack(pady=5, padx=10)
        
        def start():
            def start_thread():
                for ip in selected:
                    result = self.send_command(ip, {
                        "type": "start_process",
                        "path": path_var.get(),
                        "args": args_var.get()
                    })
                    
                    if result and result.get("status") == "success":
                        self.log(f"✓ {self.kiosks[ip]['name']}: процесс запущен")
                    else:
                        self.log(f"✗ {self.kiosks[ip]['name']}: {result.get('error', 'Error')}")
            
            Thread(target=start_thread, daemon=True).start()
            dialog.destroy()
        
        ttk.Button(dialog, text="Запустить на всех", command=start).pack(pady=10)
    
    def select_file(self):
        filename = filedialog.askopenfilename()
        if filename:
            self.file_path.set(filename)
    
    def mass_upload_file(self):
        selected = self.get_selected_kiosks()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите киоски")
            return
        
        filepath = self.file_path.get()
        if not filepath:
            messagebox.showwarning("Предупреждение", "Выберите файл")
            return
        
        def upload_thread():
            filesize = os.path.getsize(filepath)
            filename = os.path.basename(filepath)
            
            for ip in selected:
                try:
                    self.upload_status.config(text=f"Загрузка на {self.kiosks[ip]['name']}...")
                    self.log(f"Загрузка {filename} на {self.kiosks[ip]['name']}...")
                    
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(30)
                    sock.connect((ip, int(self.port_var.get())))
                    
                    sock.recv(1024)
                    sock.send(self.password_var.get().encode())
                    sock.recv(1024)
                    
                    command = {
                        "type": "upload_file",
                        "filename": filename,
                        "filesize": filesize,
                        "destination": self.dest_path.get()
                    }
                    sock.send(json.dumps(command).encode())
                    
                    ready = sock.recv(1024)
                    if b"READY" not in ready:
                        raise Exception("Kiosk not ready")
                    
                    with open(filepath, 'rb') as f:
                        while True:
                            chunk = f.read(8192)
                            if not chunk:
                                break
                            sock.send(chunk)
                    
                    size_data = sock.recv(8)
                    if size_data and len(size_data) == 8:
                        response_size = int.from_bytes(size_data, 'big')
                        response_data = b""
                        while len(response_data) < response_size:
                            chunk = sock.recv(min(4096, response_size - len(response_data)))
                            if not chunk:
                                break
                            response_data += chunk
                        result = json.loads(response_data.decode())
                    else:
                        result = {"error": "Invalid response"}
                    
                    sock.close()
                    
                    if result.get("status") == "success":
                        self.log(f"✓ {self.kiosks[ip]['name']}: файл загружен")
                    else:
                        self.log(f"✗ {self.kiosks[ip]['name']}: {result.get('error')}")
                
                except Exception as e:
                    self.log(f"✗ {self.kiosks[ip]['name']}: {str(e)}")
            
            self.upload_status.config(text="Загрузка завершена")
        
        Thread(target=upload_thread, daemon=True).start()
    
    def mass_get_sysinfo(self):
        selected = self.get_selected_kiosks()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите киоски")
            return
        
        self.sysinfo_text.delete(1.0, tk.END)
        
        def sysinfo_thread():
            for ip in selected:
                result = self.send_command(ip, {"type": "system_info"})
                
                if result and result.get("status") == "success":
                    info = f"""
{'='*60}
    {self.kiosks[ip]['name']} ({ip})
{'='*60}

CPU: {result['cpu_percent']}%

ПАМЯТЬ:
  Всего: {result['memory']['total'] / (1024**3):.2f} GB
  Доступно: {result['memory']['available'] / (1024**3):.2f} GB
  Использовано: {result['memory']['percent']}%

ДИСК:
  Всего: {result['disk']['total'] / (1024**3):.2f} GB
  Использовано: {result['disk']['used'] / (1024**3):.2f} GB
  Свободно: {result['disk']['free'] / (1024**3):.2f} GB
  Занято: {result['disk']['percent']}%

"""
                    self.sysinfo_text.insert(tk.END, info)
            
            self.log("✓ Информация получена")
        
        Thread(target=sysinfo_thread, daemon=True).start()
    
    def diagnose_kiosk(self):
        selection = self.kiosk_tree.selection()
        if not selection:
            messagebox.showwarning("Предупреждение", "Выберите киоск для диагностики")
            return
        
        item = self.kiosk_tree.item(selection[0])
        ip = item['values'][0]
        name = item['values'][1]
        
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Диагностика: {name}")
        dialog.geometry("600x500")
        
        result_text = scrolledtext.ScrolledText(dialog, wrap=tk.WORD)
        result_text.pack(fill="both", expand=True, padx=10, pady=10)
        
        def run_diagnostics():
            result_text.insert(tk.END, f"=== ДИАГНОСТИКА КИОСКА ===\n")
            result_text.insert(tk.END, f"Имя: {name}\n")
            result_text.insert(tk.END, f"IP: {ip}\n")
            result_text.insert(tk.END, f"Порт: {self.port_var.get()}\n\n")
            
            result_text.insert(tk.END, "[1/4] Проверка доступности (ping)...\n")
            
            param = "-n" if platform.system().lower() == "windows" else "-c"
            command = ["ping", param, "1", ip]
            
            try:
                output = subprocess.check_output(command, stderr=subprocess.STDOUT, timeout=5)
                result_text.insert(tk.END, "✓ Киоск отвечает на ping\n\n")
            except:
                result_text.insert(tk.END, "✗ Киоск НЕ отвечает на ping (но это может быть норма, если ping отключен)\n\n")
            
            result_text.insert(tk.END, f"[2/4] Проверка порта {self.port_var.get()}...\n")
            try:
                test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                test_sock.settimeout(3)
                result = test_sock.connect_ex((ip, int(self.port_var.get())))
                test_sock.close()
                
                if result == 0:
                    result_text.insert(tk.END, f"✓ Порт {self.port_var.get()} открыт и доступен\n\n")
                else:
                    result_text.insert(tk.END, f"✗ Порт {self.port_var.get()} ЗАКРЫТ или недоступен\n")
                    result_text.insert(tk.END, "  Возможные причины:\n")
                    result_text.insert(tk.END, "  - Сервер не запущен на киоске\n")
                    result_text.insert(tk.END, "  - Firewall блокирует порт\n")
                    result_text.insert(tk.END, "  - Неправильный номер порта\n\n")
            except Exception as e:
                result_text.insert(tk.END, f"✗ Ошибка проверки порта: {e}\n\n")
            
            result_text.insert(tk.END, "[3/4] Попытка подключения к серверу...\n")
            try:
                test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                test_sock.settimeout(5)
                test_sock.connect((ip, int(self.port_var.get())))
                
                data = test_sock.recv(1024).decode()
                if "PASSWORD" in data:
                    result_text.insert(tk.END, "✓ Сервер отвечает и запрашивает пароль\n\n")
                    
                    result_text.insert(tk.END, "[4/4] Проверка пароля...\n")
                    test_sock.send(self.password_var.get().encode())
                    auth_response = test_sock.recv(1024).decode()
                    
                    if "OK" in auth_response:
                        result_text.insert(tk.END, "✓ Пароль правильный, авторизация успешна\n")
                        
                        result_text.insert(tk.END, "\n[БОНУС] Пробуем получить список процессов...\n")
                        test_sock.send(json.dumps({"type": "ping"}).encode())
                        
                        size_data = test_sock.recv(8)
                        if size_data and len(size_data) == 8:
                            response_size = int.from_bytes(size_data, 'big')
                            response_data = b""
                            while len(response_data) < response_size:
                                chunk = test_sock.recv(min(4096, response_size - len(response_data)))
                                if not chunk:
                                    break
                                response_data += chunk
                            
                            test_response = json.loads(response_data.decode())
                            if test_response.get("status") == "success":
                                result_text.insert(tk.END, "✓ Команда выполнена успешно!\n\n")
                                result_text.insert(tk.END, "=== РЕЗУЛЬТАТ ===\n")
                                result_text.insert(tk.END, "✓✓✓ ВСЕ РАБОТАЕТ ОТЛИЧНО! ✓✓✓\n")
                            else:
                                result_text.insert(tk.END, f"⚠ Команда вернула ошибку: {test_response}\n")
                        else:
                            result_text.insert(tk.END, "⚠ Не удалось получить ответ на команду\n")
                    else:
                        result_text.insert(tk.END, "✗ НЕВЕРНЫЙ ПАРОЛЬ!\n")
                        result_text.insert(tk.END, f"  Ответ сервера: {auth_response}\n\n")
                        result_text.insert(tk.END, "=== РЕШЕНИЕ ===\n")
                        result_text.insert(tk.END, "Проверь пароль в настройках клиента\n")
                        result_text.insert(tk.END, "и пароль в коде KioskServer.exe\n")
                else:
                    result_text.insert(tk.END, f"✗ Неожиданный ответ сервера: {data}\n")
                
                test_sock.close()
                
            except socket.timeout:
                result_text.insert(tk.END, "✗ Таймаут подключения (сервер не отвечает)\n")
                result_text.insert(tk.END, "  Возможно, сервер не запущен\n\n")
            except ConnectionRefusedError:
                result_text.insert(tk.END, "✗ Подключение отклонено\n")
                result_text.insert(tk.END, "  Сервер не запущен или порт закрыт\n\n")
            except Exception as e:
                result_text.insert(tk.END, f"✗ Ошибка подключения: {e}\n\n")
            
            result_text.insert(tk.END, "\n=== РЕКОМЕНДАЦИИ ===\n")
            result_text.insert(tk.END, "Если есть ошибки:\n")
            result_text.insert(tk.END, "1. Убедись, что KioskServer.exe запущен на киоске\n")
            result_text.insert(tk.END, "2. Проверь IP адрес киоска в Radmin VPN\n")
            result_text.insert(tk.END, "3. Добавь правило в Firewall на киоске:\n")
            result_text.insert(tk.END, f"   netsh advfirewall firewall add rule name=\"Kiosk\" dir=in action=allow protocol=TCP localport={self.port_var.get()}\n")
            result_text.insert(tk.END, "4. Проверь, что пароль одинаковый в клиенте и сервере\n")
        
        Thread(target=run_diagnostics, daemon=True).start()
        
        ttk.Button(dialog, text="Закрыть", command=dialog.destroy).pack(pady=5)
    
    def save_settings(self):
        self.port = int(self.port_var.get())
        self.password = self.password_var.get()
        self.log("✓ Настройки сохранены")
    
    def save_kiosks(self):
        with open("kiosks.json", "w") as f:
            data = {ip: {"name": k["name"], "status": "Не проверен"} for ip, k in self.kiosks.items()}
            json.dump(data, f, indent=2)
    
    def load_kiosks(self):
        try:
            with open("kiosks.json", "r") as f:
                data = json.load(f)
                for ip, info in data.items():
                    self.kiosks[ip] = {
                        "name": info["name"],
                        "status": "Не проверен",
                        "socket": None
                    }
            self.update_kiosk_tree()
            self.log(f"✓ Загружено {len(self.kiosks)} киосков")
        except FileNotFoundError:
            pass

if __name__ == "__main__":
    root = tk.Tk()
    app = MultiKioskClient(root)
    root.mainloop()