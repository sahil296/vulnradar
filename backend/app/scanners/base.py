import asyncio
from abc import ABC, abstractmethod

class BaseScanner(ABC):
    def __init__(self, target: str, mode: str):
        self.target = target
        self.mode = mode

    async def run_command(self, cmd: str) -> str:
        try:
            proc = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)
            output = stdout.decode("utf-8", errors="ignore")
            if output:
                return output
            return stderr.decode("utf-8", errors="ignore")
        except asyncio.TimeoutError:
            return f"Command timed out: {cmd[:100]}"
        except Exception as e:
            return f"Command error: {str(e)}"

    @abstractmethod
    async def scan(self) -> dict:
        pass
