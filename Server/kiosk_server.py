import socket
import threading
import json
import os
import subprocess
from pathlib import Path

try:
    import psutil
except ImportError:
    print("Installing psutil...")
    subprocess.check_call(['pip', 'install', 'psutil'])
    import psutil

class KioskServer:
    def __init__(self, host='0.0.0.0', port=9999, password='test'):
        self.host = host
        self.port = port
        self.password = password
        self.upload_dir = Path("C:/KioskFiles")
        self.upload_dir.mkdir(exist_ok=True)
        self.running = True
        
    def handle_client(self, client_socket, addr):
        print(f"Connection from {addr}")
        
        try:
            client_socket.send(b"PASSWORD:")
            password = client_socket.recv(1024).decode().strip()
            
            if password != self.password:
                client_socket.send(b"ERROR:Invalid password")
                client_socket.close()
                print(f"[-] Invalid password from {addr}")
                return
            
            client_socket.send(b"OK:Authenticated")
            print(f"[+] Authenticated: {addr}")
            
            while self.running:
                try:
                    data = client_socket.recv(8192)
                    if not data:
                        break
                    
                    command = json.loads(data.decode())
                    response = self.process_command(command, client_socket)
                    
                    if response:
                        response_json = json.dumps(response).encode()
                        response_size = len(response_json)
                        
                        client_socket.send(response_size.to_bytes(8, 'big'))
                        client_socket.sendall(response_json)
                        
                except json.JSONDecodeError as e:
                    error_msg = json.dumps({"error": f"Invalid JSON: {e}"}).encode()
                    client_socket.send(len(error_msg).to_bytes(8, 'big'))
                    client_socket.sendall(error_msg)
                except Exception as e:
                    error_msg = json.dumps({"error": str(e)}).encode()
                    client_socket.send(len(error_msg).to_bytes(8, 'big'))
                    client_socket.sendall(error_msg)
                    
        except Exception as e:
            print(f"[!] Error: {e}")
        finally:
            client_socket.close()
            print(f"[-] Disconnected: {addr}")
    
    def process_command(self, command, client_socket):
        cmd_type = command.get('type')
        
        if cmd_type == 'ping':
            return {"status": "success", "message": "pong"}
        
        elif cmd_type == 'get_processes':
            return self.get_processes()
        
        elif cmd_type == 'kill_process':
            pid = command.get('pid')
            return self.kill_process(pid)
        
        elif cmd_type == 'kill_process_by_name':
            name = command.get('name')
            return self.kill_process_by_name(name)
        
        elif cmd_type == 'start_process':
            path = command.get('path')
            args = command.get('args', '')
            return self.start_process(path, args)
        
        elif cmd_type == 'system_info':
            return self.get_system_info()
        
        elif cmd_type == 'upload_file':
            filename = command.get('filename')
            filesize = command.get('filesize')
            destination = command.get('destination', str(self.upload_dir))
            return self.receive_file(client_socket, filename, filesize, destination)
        
        else:
            return {"error": "Unknown command"}
    
    def get_processes(self):
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'username', 'memory_percent', 'cpu_percent']):
            try:
                processes.append({
                    'pid': proc.info['pid'],
                    'name': proc.info['name'],
                    'username': proc.info['username'],
                    'memory': round(proc.info['memory_percent'], 2),
                    'cpu': round(proc.info['cpu_percent'], 2)
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        return {"status": "success", "processes": processes, "total": len(processes)}
    
    def kill_process(self, pid):
        try:
            process = psutil.Process(pid)
            name = process.name()
            process.kill()
            return {"status": "success", "message": f"Killed {name} (PID: {pid})"}
        except psutil.NoSuchProcess:
            return {"error": f"Process {pid} not found"}
        except psutil.AccessDenied:
            return {"error": f"Access denied for PID {pid}"}
        except Exception as e:
            return {"error": str(e)}
    
    def kill_process_by_name(self, name):
        killed = 0
        errors = []
        
        for proc in psutil.process_iter(['name']):
            try:
                if proc.info['name'].lower() == name.lower():
                    proc.kill()
                    killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                errors.append(str(e))
        
        if killed > 0:
            return {"status": "success", "message": f"Killed {killed} process(es)", "killed": killed}
        else:
            return {"error": f"Process '{name}' not found", "errors": errors}
    
    def start_process(self, path, args=''):
        try:
            if not os.path.exists(path):
                return {"error": f"File not found: {path}"}
            
            cmd = f'"{path}" {args}' if args else f'"{path}"'
            subprocess.Popen(cmd, shell=True)
            
            return {"status": "success", "message": f"Started: {path}"}
        except Exception as e:
            return {"error": f"Failed: {str(e)}"}
    
    def get_system_info(self):
        try:
            cpu = psutil.cpu_percent(interval=1)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            return {
                "status": "success",
                "cpu_percent": cpu,
                "memory": {
                    "total": mem.total,
                    "available": mem.available,
                    "percent": mem.percent
                },
                "disk": {
                    "total": disk.total,
                    "used": disk.used,
                    "free": disk.free,
                    "percent": disk.percent
                }
            }
        except Exception as e:
            return {"error": str(e)}
    
    def receive_file(self, client_socket, filename, filesize, destination):
        try:
            save_path = Path(destination) / filename
            save_path.parent.mkdir(parents=True, exist_ok=True)
            
            client_socket.send(b"READY")
            
            received = 0
            with open(save_path, 'wb') as f:
                while received < filesize:
                    chunk = client_socket.recv(min(8192, filesize - received))
                    if not chunk:
                        break
                    f.write(chunk)
                    received += len(chunk)
            
            return {
                "status": "success",
                "message": "File uploaded",
                "path": str(save_path),
                "size": received
            }
        except Exception as e:
            return {"error": f"Upload failed: {str(e)}"}
    
    def start(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            server.bind((self.host, self.port))
            server.listen(10)
            
            print("=" * 50)
            print("  KIOSK REMOTE SERVER")
            print("=" * 50)
            print(f"Server running on {self.host}:{self.port}")
            print(f"Upload folder: {self.upload_dir}")
            print(f"Password: {'*' * len(self.password)}")
            print("Waiting for connections...")
            print("=" * 50)
            
            while self.running:
                try:
                    client, addr = server.accept()
                    handler = threading.Thread(
                        target=self.handle_client,
                        args=(client, addr),
                        daemon=True
                    )
                    handler.start()
                except KeyboardInterrupt:
                    break
                    
        except Exception as e:
            print(f"[!] Server error: {e}")
        finally:
            print("\n[*] Shutting down server...")
            self.running = False
            server.close()

if __name__ == "__main__":
    PASSWORD = "test"
    
    print("\n!!! IMPORTANT !!!")
    print(f"Current password: {PASSWORD}")
    print("Make sure to use the same password in client!\n")
    
    server = KioskServer(host='0.0.0.0', port=9999, password=PASSWORD)
    
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[*] Server stopped by user")
    except Exception as e:
        print(f"\n[!] Fatal error: {e}")
        input("Press Enter to exit...")