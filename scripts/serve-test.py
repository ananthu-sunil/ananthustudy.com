import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class Handler(SimpleHTTPRequestHandler):
 def translate_path(self,path):
  f=super().translate_path(path)
  return f+'.html' if os.path.isfile(f+'.html') else f
os.chdir('out')
ThreadingHTTPServer(('127.0.0.1',3000),Handler).serve_forever()
