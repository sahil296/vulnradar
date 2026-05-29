import asyncio
import subprocess
from abc import ABC, abstractmethod
from typing import AsyncGenerator

class BaseScanner(ABC):
    def __init__(self, target: str, mode: str):
        self.target = target
        self.mode = mode

    async def run_command(self, cmd: str) -> str:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        return stdout.decode("utf-8", errors="ignore")

    @abstractmethod
    async def scan(self) -> dict:
        pass