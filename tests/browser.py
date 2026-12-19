"""Use adb reverse tcp:38421 tcp:38421. Visit /set/01 or /read. Only synthetic values are logged."""

import pathlib
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if re.fullmatch(
            r"/proof/(set|read)/(01|04|none)/(01|04|none)/(01|04|none)", self.path
        ):
            print(self.path, flush=True)
            with pathlib.Path("work/proof.log").open("a") as f:
                print(self.path, file=f)
            self.send_response(204)
            self.end_headers()
            return
        if not re.fullmatch(r"/(read|set/(01|04))", self.path):
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"""<!doctype html><meta name=viewport content="width=device-width"><title>Opera test</title><h1>Local storage test</h1><p></p><script>
        let [,mode,id]=location.pathname.split('/');
        let get=()=>[document.cookie.match(/ope_slot=(01|04)/)?.[1]||'none',localStorage.ope_slot||'none'];
        let before=get();
        if(mode=='set'){document.cookie='ope_slot='+id+'; Path=/; Max-Age=3600; SameSite=Lax';localStorage.ope_slot=id;}
        let after=get();
        document.querySelector('p').textContent='Cookie / local storage: '+after.join(' / ');
        if(after[0]===after[1])fetch('/proof/'+mode+'/'+before.join('/')+'/'+after[0]);
        </script>""")


HTTPServer(("127.0.0.1", 38421), Handler).serve_forever()
