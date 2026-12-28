"""本地端口转发：127.0.0.1:8188 → ADL 容器内的 ComfyUI（127.0.0.1:8188）。

需要本地安装 paramiko，并通过环境变量提供 ADL 登录密码，例如（PowerShell）：
    $env:ADL_PASSWORD = "..."
    python scripts/adl_tunnel.py

默认连接 connect.bjb2.seetacloud.com:11431，用户 root。
也可以用 --local-port / --remote-port 调整转发端口。
"""

from __future__ import annotations

import argparse
import os
import select
import socket
import sys
import threading
import time

import paramiko


def _pipe(local: socket.socket, transport: paramiko.Transport, rhost: str, rport: int) -> None:
    try:
        chan = transport.open_channel("direct-tcpip", (rhost, rport), local.getpeername())
    except Exception as exc:  # noqa: BLE001
        print(f"[tunnel] channel open failed: {exc}", file=sys.stderr, flush=True)
        local.close()
        return
    if chan is None:
        local.close()
        return
    try:
        while True:
            readable, _, _ = select.select([local, chan], [], [], 1.0)
            if local in readable:
                data = local.recv(65536)
                if not data:
                    break
                chan.sendall(data)
            if chan in readable:
                data = chan.recv(65536)
                if not data:
                    break
                local.sendall(data)
    except Exception:
        pass
    finally:
        try:
            chan.close()
        except Exception:
            pass
        local.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ssh-host", default=os.getenv("ADL_HOST", "connect.bjb2.seetacloud.com"))
    parser.add_argument("--ssh-port", type=int, default=int(os.getenv("ADL_SSH_PORT", "11431")))
    parser.add_argument("--user", default=os.getenv("ADL_USER", "root"))
    parser.add_argument("--local-port", type=int, default=int(os.getenv("ADL_LOCAL_PORT", "8188")))
    parser.add_argument("--remote-port", type=int, default=int(os.getenv("ADL_REMOTE_PORT", "8188")))
    args = parser.parse_args()

    password = os.getenv("ADL_PASSWORD")
    if not password:
        raise SystemExit("请通过环境变量 ADL_PASSWORD 提供 ADL 登录密码")

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", args.local_port))
    listener.listen(16)
    listener.settimeout(1.0)
    print(
        f"[tunnel] 127.0.0.1:{args.local_port} -> {args.ssh_host}:{args.ssh_port} -> "
        f"127.0.0.1:{args.remote_port}",
        flush=True,
    )
    try:
        while True:
            client = None
            try:
                client = paramiko.SSHClient()
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                client.connect(
                    args.ssh_host,
                    port=args.ssh_port,
                    username=args.user,
                    password=password,
                    timeout=20,
                    look_for_keys=False,
                    allow_agent=False,
                )
                transport = client.get_transport()
                if transport is None:
                    raise RuntimeError("SSH transport unavailable")
                transport.set_keepalive(30)
                print("[tunnel] SSH connected", flush=True)
                while transport.is_active():
                    try:
                        local, _ = listener.accept()
                    except socket.timeout:
                        continue
                    threading.Thread(
                        target=_pipe,
                        args=(local, transport, "127.0.0.1", args.remote_port),
                        daemon=True,
                    ).start()
                print("[tunnel] SSH session lost; reconnecting...", flush=True)
            except KeyboardInterrupt:
                raise
            except Exception as exc:  # noqa: BLE001
                print(f"[tunnel] SSH connection failed: {exc}", flush=True)
            finally:
                if client is not None:
                    try:
                        client.close()
                    except Exception:
                        pass
            time.sleep(3)
    except KeyboardInterrupt:
        pass
    finally:
        listener.close()


if __name__ == "__main__":
    main()
