# -*- coding: utf-8 -*-

"""
系统健康检查（仅标准库，不额外引入依赖）。

判定规则：
- HTTP 200/302/401/403 -> 服务可达；
- HTTP 5xx             -> 服务异常；
- DNS/超时/连接失败     -> 不可达；
- SSL 证书错误          -> 证书异常；
- 不做登录，不判断账号权限；
- 健康检查只作为诊断，不阻断 Chrome 打开系统。
"""

from __future__ import annotations

import socket
import ssl
import time
import urllib.error
import urllib.request

from dataclasses import dataclass

from shared.config import APP_VERSION, HEALTH_TIMEOUT, SystemDef


STATUS_OK = "ok"
STATUS_WARN = "warn"
STATUS_ERROR = "error"
STATUS_UNREACHABLE = "unreachable"
STATUS_NETWORK = "network"
STATUS_SSL = "ssl"
STATUS_UNCONFIGURED = "unconfigured"
STATUS_UNKNOWN = "unknown"

STATUS_LABELS = {
    STATUS_OK: "正常",
    STATUS_WARN: "异常",
    STATUS_ERROR: "服务异常",
    STATUS_UNREACHABLE: "不可达",
    STATUS_NETWORK: "网络异常",
    STATUS_SSL: "证书异常",
    STATUS_UNCONFIGURED: "未配置地址",
    STATUS_UNKNOWN: "未知",
}


@dataclass(frozen=True)
class HealthResult:
    key: str
    status: str
    elapsed_ms: int = 0
    detail: str = ""

    @property
    def label(self) -> str:
        return STATUS_LABELS.get(self.status, "未知")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """禁止自动跟随跳转，以便按原始状态码判定 302。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _elapsed(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _classify(key: str, code: int, started: float) -> HealthResult:
    if code in (401, 403) or 200 <= code < 400:
        status = STATUS_OK
    elif 500 <= code < 600:
        status = STATUS_ERROR
    else:
        status = STATUS_WARN

    return HealthResult(key, status, _elapsed(started), f"HTTP {code}")


def _from_reason(key: str, reason: object, started: float) -> HealthResult:
    elapsed = _elapsed(started)
    text = str(reason).lower()

    if isinstance(reason, ssl.SSLCertVerificationError):
        return HealthResult(key, STATUS_SSL, elapsed, "SSL 证书验证失败")

    if "certificate" in text or "ssl" in text or "tls" in text:
        return HealthResult(key, STATUS_SSL, elapsed, "SSL/TLS 异常")

    if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in text:
        return HealthResult(key, STATUS_UNREACHABLE, elapsed, "连接超时")

    if (
        isinstance(reason, socket.gaierror)
        or "getaddrinfo" in text
        or "name or service" in text
    ):
        return HealthResult(key, STATUS_UNREACHABLE, elapsed, "DNS 解析失败")

    if isinstance(reason, ConnectionRefusedError) or "refused" in text:
        return HealthResult(key, STATUS_UNREACHABLE, elapsed, "连接被拒绝")

    if "unreachable" in text or "network" in text:
        return HealthResult(key, STATUS_NETWORK, elapsed, "网络不可达")

    return HealthResult(key, STATUS_NETWORK, elapsed, "网络异常")


def check_one(system: SystemDef, timeout: float = HEALTH_TIMEOUT) -> HealthResult:
    """单系统健康检查。不登录、不判断账号权限。"""
    if not system.url:
        return HealthResult(system.key, STATUS_UNCONFIGURED, 0, "未配置地址")

    started = time.monotonic()

    opener = urllib.request.build_opener(_NoRedirect())

    request = urllib.request.Request(
        system.url,
        method="GET",
        headers={"User-Agent": f"FioriGo/{APP_VERSION} HealthCheck"},
    )

    try:
        with opener.open(request, timeout=timeout) as response:
            code = getattr(response, "status", None) or response.getcode()

        return _classify(system.key, int(code), started)

    except urllib.error.HTTPError as exc:
        return _classify(system.key, exc.code, started)

    except urllib.error.URLError as exc:
        return _from_reason(system.key, exc.reason, started)

    except (TimeoutError, socket.timeout):
        return HealthResult(
            system.key,
            STATUS_UNREACHABLE,
            _elapsed(started),
            "连接超时",
        )

    except ssl.SSLCertVerificationError:
        return HealthResult(
            system.key,
            STATUS_SSL,
            _elapsed(started),
            "SSL 证书验证失败",
        )

    except Exception as exc:
        return HealthResult(
            system.key,
            STATUS_NETWORK,
            _elapsed(started),
            type(exc).__name__,
        )
