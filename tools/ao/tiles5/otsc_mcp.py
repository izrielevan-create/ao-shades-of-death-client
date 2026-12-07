"""minimal stdio MCP client for `otscreator mcp` (JSON-RPC lines)"""
import json,subprocess,sys,os,threading,time
class MCP:
    def __init__(s,cmd):
        s.p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open('/tmp/otsc_mcp.err','a'),env=dict(os.environ,DISPLAY=os.environ.get('DISPLAY',':98')))
        s.i=0
        s.call_raw('initialize',{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"ao","version":"1"}})
        s.send({"jsonrpc":"2.0","method":"notifications/initialized"})
    def send(s,m): s.p.stdin.write((json.dumps(m)+"\n").encode()); s.p.stdin.flush()
    def call_raw(s,method,params):
        s.i+=1; s.send({"jsonrpc":"2.0","id":s.i,"method":method,"params":params})
        while True:
            l=s.p.stdout.readline()
            if not l: raise SystemExit("eof")
            try: m=json.loads(l)
            except: continue
            if m.get('id')==s.i: return m
    def tool(s,_name,**a):
        r=s.call_raw('tools/call',{"name":_name,"arguments":a})
        return r
