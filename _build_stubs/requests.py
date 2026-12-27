# -*- coding: utf-8 -*-
"""requests 占位模块（仅打包时使用）。

离线发行版不提供网络功能，本文件只在 PyInstaller 构建时通过 pathex 生效，
用于满足 RapidOCR 顶层 ``import requests``，避免把 requests / urllib3 /
OpenSSL 整套依赖打进安装包。程序里任何代码都不应调用它；若误调用会抛异常。
"""


class RequestException(Exception):
    """网络请求不可用。"""


class ConnectionError(RequestException):
    """网络请求不可用。"""


class Timeout(RequestException):
    """网络请求不可用。"""


class Response:
    """占位类型，仅用于类型注解。"""


def get(*args, **kwargs):
    raise RequestException("离线版本不包含网络请求功能")


def post(*args, **kwargs):
    raise RequestException("离线版本不包含网络请求功能")


def request(*args, **kwargs):
    raise RequestException("离线版本不包含网络请求功能")
