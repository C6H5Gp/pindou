# -*- coding: utf-8 -*-
"""python3 -m pindou.web --port 8765"""
from __future__ import annotations

import argparse
import sys

from .app import create_server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pindou.web", description="拼豆图纸网页服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认仅本机）")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--out", default=None, help="产物目录（默认 out/web）")
    args = parser.parse_args(argv)

    httpd = create_server(args.host, args.port, args.out)
    host, port = httpd.server_address[:2]
    print(f"pindou web 已启动： http://{host}:{port}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("bye", file=sys.stderr)
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
