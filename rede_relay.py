"""rede_relay.py — Servidor relay gratuito para sincronizar a Rede AmX entre IPs.

Uso:
    python rede_relay.py [porta]

Por defeito escuta na porta 50501. Coloca este ficheiro num PC/VPS com IP
publico (ou com port-forwarding) e configura na app:
    Administração → Aplicação → Host do relay + Porta
"""
import socket
import threading
import sys


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 50501
    host = "0.0.0.0"
    clients = []
    lock = threading.Lock()

    def broadcast(data, sender=None):
        with lock:
            for c in list(clients):
                if c is sender:
                    continue
                try:
                    c.sendall((data + "\n").encode("utf-8"))
                except Exception:
                    try:
                        clients.remove(c)
                    except ValueError:
                        pass
                    try:
                        c.close()
                    except Exception:
                        pass

    def handle(conn):
        with lock:
            clients.append(conn)
        buf = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        broadcast(line.decode("utf-8", "replace"), conn)
        except Exception:
            pass
        finally:
            with lock:
                if conn in clients:
                    clients.remove(conn)
            try:
                conn.close()
            except Exception:
                pass

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen()
    print(f"[rede_relay] a escutar em {host}:{port}")
    try:
        while True:
            conn, addr = srv.accept()
            print(f"[rede_relay] cliente ligado: {addr}")
            threading.Thread(target=handle, args=(conn,), daemon=True).start()
    except KeyboardInterrupt:
        print("\n[rede_relay] a encerrar.")
    finally:
        srv.close()


if __name__ == "__main__":
    main()