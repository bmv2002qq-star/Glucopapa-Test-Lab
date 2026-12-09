"""Synthetic xDrip HTTP transport. Host loopback only, no CGM access."""
import json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import contextmanager
from .xdrip import serialize_window

class Feed:
    MODES = ('normal','empty','unavailable','stale','invalid_json','wrong_unit','duplicate','conflict')
    def __init__(self, fixture):
        serialize_window(fixture,1)
        self.fixture=json.loads(json.dumps(fixture)); self.mode='normal'; self.requests=[]; self.lock=threading.Lock()
    def set_mode(self,mode):
        if mode not in self.MODES: raise ValueError('unknown mode')
        with self.lock: self.mode=mode
    def response(self,path):
        with self.lock:
            self.requests.append(path)
            if len(self.requests)>1000: del self.requests[:-1000]
            if path not in ('/sgv.json?count=1','/sgv.json?count=288'): return 404,b'{}'
            n=int(path.split('=')[1]); mode=self.mode
            if mode=='unavailable': return 503,b'{}'
            if mode=='invalid_json': return 200,b'[{invalid'
            rows=serialize_window(self.fixture,n)
            if mode=='empty': rows=[]
            elif mode=='stale': rows=[{**r,'date':r['date']-3600000} for r in rows]
            elif mode=='wrong_unit': rows=[{**r,'sgv':6.3,'units_hint':'mmol/L'} for r in rows]
            elif mode in ('duplicate','conflict') and rows:
                r=dict(rows[0]); r['sgv']+=int(mode=='conflict'); rows=[rows[0],r]+rows[1:]
                if n>1: rows=rows[:n]
            return 200,json.dumps(rows,separators=(',',':'),allow_nan=False).encode('ascii')

@contextmanager
def serve(feed,port=17580):
    if type(port) is not int or not 0<=port<=65535: raise ValueError('invalid port')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            code,body=feed.response(self.path)
            self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body)
    class Server(ThreadingHTTPServer):
        allow_reuse_address=False
        daemon_threads=True
    with Server(('127.0.0.1',port),Handler) as server:
        worker=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.05},daemon=True);worker.start()
        try: yield server.server_address[1]
        finally: server.shutdown();worker.join(3)
