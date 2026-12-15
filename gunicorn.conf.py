"""Gunicorn settings for production (Render).

One worker process with threads: the rate limiter keeps its counters in memory,
so a single process keeps the limits accurate. Threads still allow concurrent requests.
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '10000')}"  # Render tells us the port in $PORT
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
timeout = 60
forwarded_allow_ips = "*"   # Render's proxy terminates TLS and forwards the request
accesslog = "-"             # access log to stdout, visible in the Render dashboard
errorlog = "-"
loglevel = "info"
