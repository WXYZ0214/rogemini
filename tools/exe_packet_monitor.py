#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接掛鉤指定 EXE 的 Winsock send/recv（不需改 clientinfo、不需轉發埠）。

依賴：pip install frida psutil
"""

from __future__ import annotations

import struct
import threading
from pathlib import Path
from typing import Callable, Optional

from map_packet_proxy import (
    DEFAULT_LOG,
    LOG_MODE_GUILD,
    LOG_MODE_SESSION,
    PacketFramer,
    ProxyLogger,
    build_default_packet_db,
)

StatusCallback = Callable[[str], None]
LogCallback = Callable[[str, str], None]

FRIDA_SCRIPT = r"""
'use strict';

function bytesFrom(ptr, len) {
  if (len <= 0 || len > 131072) return null;
  try {
    return Array.from(new Uint8Array(Memory.readByteArray(ptr, len)));
  } catch (e) {
    return null;
  }
}

function hookSend(name) {
  var addr = Module.findExportByName('ws2_32.dll', name);
  if (!addr) return;
  Interceptor.attach(addr, {
    onEnter: function (args) {
      this.buf = args[1];
      this.len = args[2].toInt32();
    },
    onLeave: function (retval) {
      var n = retval.toInt32();
      if (n <= 0) return;
      var take = Math.min(n, this.len);
      var data = bytesFrom(this.buf, take);
      if (data) send({ dir: 'OUT', api: name, data: data });
    }
  });
}

function hookRecv(name) {
  var addr = Module.findExportByName('ws2_32.dll', name);
  if (!addr) return;
  Interceptor.attach(addr, {
    onEnter: function (args) {
      this.buf = args[1];
      this.cap = args[2].toInt32();
    },
    onLeave: function (retval) {
      var n = retval.toInt32();
      if (n <= 0) return;
      var take = Math.min(n, this.cap);
      var data = bytesFrom(this.buf, take);
      if (data) send({ dir: 'IN', api: name, data: data });
    }
  });
}

hookSend('send');
hookRecv('recv');
hookSend('sendto');
hookRecv('recvfrom');

function hookWSASend() {
  var addr = Module.findExportByName('ws2_32.dll', 'WSASend');
  if (!addr) return;
  Interceptor.attach(addr, {
    onEnter: function (args) {
      this.lpBuffers = args[1];
      this.lpBytesSent = args[3];
    },
    onLeave: function (retval) {
      if (retval.toInt32() !== 0) return;
      var n = Memory.readU32(this.lpBytesSent);
      if (n <= 0) return;
      var buf = Memory.readPointer(this.lpBuffers);
      var data = bytesFrom(buf, n);
      if (data) send({ dir: 'OUT', api: 'WSASend', data: data });
    }
  });
}

function hookWSARecv() {
  var addr = Module.findExportByName('ws2_32.dll', 'WSARecv');
  if (!addr) return;
  Interceptor.attach(addr, {
    onEnter: function (args) {
      this.lpBuffers = args[1];
      this.lpBytesRecvd = args[3];
    },
    onLeave: function (retval) {
      if (retval.toInt32() !== 0) return;
      var n = Memory.readU32(this.lpBytesRecvd);
      if (n <= 0) return;
      var buf = Memory.readPointer(this.lpBuffers);
      var data = bytesFrom(buf, n);
      if (data) send({ dir: 'IN', api: 'WSARecv', data: data });
    }
  });
}

hookWSASend();
hookWSARecv();
"""


def find_processes_by_exe(exe_name: str) -> list[tuple[int, str]]:
    """回傳 [(pid, exe_path), ...]"""
    try:
        import psutil
    except ImportError:
        return []

    exe_name = exe_name.lower()
    if not exe_name.endswith(".exe"):
        exe_name += ".exe"

    found: list[tuple[int, str]] = []
    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if name == exe_name:
                found.append((proc.info["pid"], proc.info.get("exe") or name))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found


def list_process_connections(pid: int) -> list[str]:
    try:
        import psutil
        proc = psutil.Process(pid)
        lines = []
        for c in proc.connections(kind="tcp"):
            if c.status != "ESTABLISHED":
                continue
            lip = c.laddr.ip if c.laddr else "?"
            lport = c.laddr.port if c.laddr else 0
            rip = c.raddr.ip if c.raddr else "?"
            rport = c.raddr.port if c.raddr else 0
            lines.append(f"{lip}:{lport} -> {rip}:{rport}")
        return lines
    except Exception as exc:
        return [f"無法讀取連線: {exc}"]


def ensure_frida() -> tuple[bool, str]:
    try:
        import frida  # noqa: F401
        return True, "Frida 已就緒"
    except ImportError:
        return False, "請先安裝：pip install frida psutil"


class ExePacketMonitor:
    """掛鉤指定進程的 Winsock，記錄送收 bytes。"""

    def __init__(
        self,
        exe_name: str = "freero.exe",
        pid: Optional[int] = None,
        log_path: Path = DEFAULT_LOG,
        log_mode: str = LOG_MODE_SESSION,
        on_line: Optional[LogCallback] = None,
        on_status: Optional[StatusCallback] = None,
    ):
        self.exe_name = exe_name
        self.pid = pid
        self.log_path = log_path
        self.log_mode = log_mode
        self.on_line = on_line
        self.on_status = on_status
        self.logger = ProxyLogger(log_path, log_mode, on_line)
        self.packet_db = build_default_packet_db()
        self._framer_out = PacketFramer(self.packet_db)
        self._framer_in = PacketFramer(self.packet_db)
        self._session: Optional[object] = None
        self._running = False
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self._running

    def _status(self, msg: str) -> None:
        if self.on_status:
            self.on_status(msg)
        self.logger.status(msg)

    def _on_frida_message(self, message: dict, _data) -> None:
        if message.get("type") == "send":
            payload = message.get("payload") or {}
            data = payload.get("data")
            direction = payload.get("dir")
            if not data or not direction:
                return
            raw = bytes(data)
            api = payload.get("api", "")
            channel = "EXE"
            if direction == "OUT":
                packets, raws = self._framer_out.push(raw)
                dir_label = "C->S"
                framer = self._framer_out
            else:
                packets, raws = self._framer_in.push(raw)
                dir_label = "S->C"
                framer = self._framer_in

            for pkt in packets:
                self.logger.log(channel, dir_label, pkt)
            for chunk in raws:
                self.logger.log_raw(channel, dir_label, chunk)
        elif message.get("type") == "error":
            self._status(f"Frida 錯誤: {message.get('description', message)}")

    def start(self) -> tuple[bool, str]:
        ok, msg = ensure_frida()
        if not ok:
            return False, msg

        import frida

        targets = []
        if self.pid:
            targets = [(self.pid, self.exe_name)]
        else:
            targets = find_processes_by_exe(self.exe_name)

        if not targets:
            return False, f"找不到執行中的 {self.exe_name}，請先開啟遊戲客戶端"

        if len(targets) > 1 and not self.pid:
            # 多開時用第一個；GUI 可之後讓使用者選
            self._status(f"找到 {len(targets)} 個 {self.exe_name}，掛鉤 PID {targets[0][0]}")

        pid, exe_path = targets[0]
        self.pid = pid

        try:
            session = frida.attach(pid)
            script = session.create_script(FRIDA_SCRIPT)
            script.on("message", self._on_frida_message)
            script.load()
            self._session = session
            self._running = True
            conns = list_process_connections(pid)
            self._status(f"已掛鉤 {self.exe_name} PID={pid} ({exe_path})")
            for line in conns:
                self._status(f"  連線: {line}")
            return True, f"監控中 PID {pid}"
        except Exception as exc:
            return False, f"掛鉤失敗: {exc}"

    def stop(self) -> None:
        with self._lock:
            if self._session is not None:
                try:
                    self._session.detach()
                except Exception:
                    pass
                self._session = None
            self._running = False
            self._status("進程掛鉤已停止")
