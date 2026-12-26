# One long-chat turn against the engine, STREAMING (used for the recall re-runs on a test PC).
# Streams POST /api/v1/chat/ (stream=true, stream_status=true) so a run can apply the hang criterion:
#   FINDING = no answer AND no slow-note AND no growing text at the deadline. Any bytes at all (a status note OR
#   answer tokens) within the deadline => DESIGNED, not a finding. A true hang produces ZERO bytes for `deadline` s.
# Prints ONE json line: {ok, chat_id, first_s, total_s, bytes, grew, timed_out, status_code, text, err}
# Usage: python -I lc_turn.py --api URL --token BEARER --ws N [--chat N] --model M --msg TEXT --today YYYY-MM-DD --deadline 600
# NOTE: stdout JSON is ensure_ascii=True (pure ASCII \uXXXX) so a cp1252 console cannot crash the write on
#       non-ASCII answers (emoji / Persian / typographic chars); PowerShell ConvertFrom-Json unescapes it losslessly.
import sys, json, time, socket, urllib.request, urllib.error

def arg(name, default=None):
    a = sys.argv
    return a[a.index('--'+name)+1] if ('--'+name) in a else default

api      = arg('api', 'http://127.0.0.1:5173').rstrip('/')
token    = arg('token', '')
ws       = int(arg('ws', '0'))
chat     = arg('chat', '')
model    = arg('model', '')
msg      = arg('msg', '')
today    = arg('today', '')
deadline = float(arg('deadline', '600'))

body = {'workspace_id': ws, 'message': msg, 'stream': True, 'stream_status': True,
        'provider': 'ollama'}
if model: body['model'] = model
if today: body['today'] = today
if chat:  body['chat_id'] = int(chat)

out = {'ok': False, 'chat_id': chat, 'first_s': None, 'total_s': None, 'bytes': 0,
       'grew': False, 'timed_out': False, 'status_code': 0, 'text': '', 'err': ''}

data = json.dumps(body).encode('utf-8')
req = urllib.request.Request(api + '/api/v1/chat/', data=data, method='POST',
      headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token})
start = time.time()
try:
    resp = urllib.request.urlopen(req, timeout=deadline + 15)
    out['status_code'] = resp.getcode()
    cid = resp.headers.get('X-Chat-ID')
    if cid: out['chat_id'] = cid
    chunks = []
    first = None
    while True:
        if time.time() - start > deadline:
            out['timed_out'] = True
            break
        try:
            resp.fp._sock.settimeout(max(1.0, deadline - (time.time() - start)))
        except Exception:
            pass
        try:
            chunk = resp.read(512)
        except socket.timeout:
            out['timed_out'] = True
            break
        if not chunk:
            break
        if first is None:
            first = time.time() - start
        chunks.append(chunk)
    raw = b''.join(chunks)
    out['bytes'] = len(raw)
    out['grew'] = len(raw) > 0
    out['first_s'] = round(first, 2) if first is not None else None
    out['total_s'] = round(time.time() - start, 2)
    out['text'] = raw.decode('utf-8', 'replace')
    out['ok'] = (not out['timed_out']) and out['status_code'] == 200
except urllib.error.HTTPError as e:
    out['status_code'] = e.code
    out['err'] = 'HTTP %d: %s' % (e.code, (e.read()[:300].decode('utf-8', 'replace')))
    out['total_s'] = round(time.time() - start, 2)
except Exception as e:
    out['err'] = '%s: %s' % (type(e).__name__, e)
    out['total_s'] = round(time.time() - start, 2)

sys.stdout.write(json.dumps(out, ensure_ascii=True))

