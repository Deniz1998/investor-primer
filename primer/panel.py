"""Loopback-only authenticated control panel, not an internet-facing application server."""
import hmac
import http.server
import json
import secrets
from pathlib import Path
from urllib.parse import parse_qs,urlsplit

from .panel_state import PanelState


class PanelServer(http.server.ThreadingHTTPServer):
    daemon_threads=True

    def __init__(self,address,state):
        if address[0] != '127.0.0.1':
            raise ValueError('The private control panel may only bind to 127.0.0.1')
        self.state=state
        self.token=secrets.token_urlsafe(32)
        super().__init__(address,PanelHandler)


class PanelHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self,format,*args):
        # Avoid logging query strings, labels or credentials.
        pass

    def send(self,status,content,mime='application/json; charset=utf-8'):
        body=json.dumps(content,ensure_ascii=False).encode() if mime.startswith('application/json') else content
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def host_ok(self):
        allowed={'127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)}
        return self.headers.get('Host','') in allowed

    def authorized(self):
        token=self.headers.get('X-Panel-Token','')
        if not self.host_ok() or not hmac.compare_digest(token,self.server.token):
            return False
        origin=self.headers.get('Origin')
        return origin is None or origin in {'http://127.0.0.1:'+str(self.server.server_port),
                                            'http://localhost:'+str(self.server.server_port)}

    def do_GET(self):
        if not self.host_ok():
            self.send(403,{'error':'Invalid host'})
            return
        route=urlsplit(self.path)
        if route.path in ('/','/app.js','/style.css'):
            name={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}[route.path]
            mime={'/':'text/html; charset=utf-8','/app.js':'application/javascript; charset=utf-8','/style.css':'text/css; charset=utf-8'}[route.path]
            self.send(200,(Path(__file__).parent/'panel_assets'/name).read_bytes(),mime)
            return
        if not self.authorized():
            self.send(403,{'error':'Private panel session required. Open the launch URL printed in your terminal.'})
            return
        try:
            company=parse_qs(route.query).get('company',['Microsoft'])[0]
            if route.path=='/api/state':
                self.send(200,self.server.state.view(company))
            elif route.path=='/api/jobs':
                self.send(200,{'jobs':self.server.state.jobs(),'active_job':self.server.state.active,'cloud':self.server.state.cloud})
            elif route.path=='/api/packet':
                kind=parse_qs(route.query).get('kind',['trust'])[0]
                if kind not in ('trust','disagreement'): raise ValueError('Invalid packet kind')
                with self.server.state.mutex:
                    self.send(200,{'packet':self.server.state.packet(company,kind=='disagreement')})
            else:
                self.send(404,{'error':'Not found'})
        except (ValueError,KeyError) as exc:
            self.send(400,{'error':str(exc)})
        except Exception:
            self.send(500,{'error':'Could not read panel state. Check snapshot integrity and synchronization.'})

    def do_POST(self):
        if not self.authorized():
            self.send(403,{'error':'Invalid session, host or origin'})
            return
        try:
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                raise ValueError('JSON requests only')
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=32768: raise ValueError('Request body exceeds limits')
            value=json.loads(self.rfile.read(size))
            if not isinstance(value,dict): raise ValueError('JSON object required')
            route=urlsplit(self.path).path
            if route=='/api/action':
                job=self.server.state.submit(value.get('action'),value.get('company','Microsoft'),
                                             value.get('source_id'),value.get('confirmed',False))
                self.send(202,{'job':job})
            elif route=='/api/labels':
                company=value.get('company')
                if not isinstance(company,str) or not 1<=len(company)<=150: raise ValueError('Invalid company')
                if value.get('kind') not in ('trust','disagreement'): raise ValueError('Invalid packet kind')
                if not isinstance(value.get('values'),dict): raise ValueError('Label values required')
                result=self.server.state.save_labels(company,value['kind']=='disagreement',value.get('index'),value['values'])
                self.send(200,result)
            else: self.send(404,{'error':'Not found'})
        except (ValueError,KeyError,TypeError) as exc:
            self.send(400,{'error':str(exc)})
        except RuntimeError as exc:
            self.send(409,{'error':str(exc)})
        except Exception:
            self.send(500,{'error':'Panel action failed safely. Inspect the job history.'})


def serve(root,seed,port=8002,open_browser=False):
    state=PanelState(root,seed)
    server=PanelServer(('127.0.0.1',port),state)
    url='http://127.0.0.1:'+str(server.server_port)+'/#token='+server.token
    print('Private control panel (do not share this local session URL):\n'+url,flush=True)
    print('Research actions run in GitHub Actions. Labels are stored locally. Ctrl-C stops the panel, not dispatched cloud jobs.',flush=True)
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    project=Path(__file__).resolve().parents[1]
    parser.add_argument('--port',type=int,default=8002)
    parser.add_argument('--state',default=str(project/'panel-state'))
    parser.add_argument('--seed',default=str(project/'data'))
    parser.add_argument('--open',action='store_true')
    args=parser.parse_args()
    serve(args.state,args.seed,args.port,args.open)