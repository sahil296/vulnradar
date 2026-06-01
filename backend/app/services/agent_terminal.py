import asyncio
import threading

from fastapi import WebSocket


RUNNER_CONTAINERS = {
    "linux": ("vulnradar-linux-runner", "/bin/sh"),
    "python": ("vulnradar-python-runner", "python -q"),
}


async def bridge_terminal(websocket: WebSocket, runner: str) -> None:
    if runner not in RUNNER_CONTAINERS:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    container_name, command = RUNNER_CONTAINERS[runner]
    loop = asyncio.get_running_loop()
    stop_event = threading.Event()

    try:
        import docker

        client = docker.APIClient()
        exec_id = client.exec_create(
            container_name,
            command,
            stdin=True,
            stdout=True,
            stderr=True,
            tty=True,
            workdir="/workspace",
        )["Id"]
        stream = client.exec_start(exec_id, socket=True, tty=True)
        raw_socket = stream._sock
        raw_socket.settimeout(0.2)
    except Exception as exc:
        await websocket.send_text(f"\r\n[terminal unavailable] {exc}\r\n")
        await websocket.close(code=1011)
        return

    async def send_text(text: str) -> None:
        try:
            await websocket.send_text(text)
        except Exception:
            stop_event.set()

    def reader() -> None:
        while not stop_event.is_set():
            try:
                data = raw_socket.recv(4096)
                if not data:
                    stop_event.set()
                    break
                asyncio.run_coroutine_threadsafe(
                    send_text(data.decode("utf-8", errors="ignore")),
                    loop,
                )
            except TimeoutError:
                continue
            except Exception:
                if not stop_event.is_set():
                    asyncio.run_coroutine_threadsafe(send_text("\r\n[terminal disconnected]\r\n"), loop)
                stop_event.set()
                break

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    try:
        while not stop_event.is_set():
            message = await websocket.receive_text()
            raw_socket.send(message.encode("utf-8", errors="ignore"))
    except Exception:
        stop_event.set()
    finally:
        stop_event.set()
        try:
            raw_socket.close()
        except Exception:
            pass
