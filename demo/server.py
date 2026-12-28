"""Local demo of the WorkforceIQ policy assistant. Standard library only.

python3 -B demo/server.py [--port 8765] [--no-browser]

The page talks to this server on 127.0.0.1. Answers come from the unchanged C2 flow
(ai-benchmark/c0-c3/experiment.py) and the local Ollama model. Conversations are kept in
memory only. The role is picked on the page for simulation. There is no login.
"""
import argparse
import copy
import json
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True      # Leave no cache files in the benchmark folders.
HERE = Path(__file__).resolve().parent
BENCH = HERE.parent/'ai-benchmark'
sys.path.insert(0, str(BENCH/'c0-c3'))
import experiment as c2     # noqa: E402

c, run = c2.c, c2.run
HOST = '127.0.0.1'
MAX_QUESTION = 1000
MAX_TURNS = 10
MAX_CONVERSATIONS = 50
MAX_CHAT = 9        # Small talk messages sent to the model, starting and ending with the user.
# The answer about the model below says that nothing leaves this computer. That is true only for a local
# model, so rewrite it before connecting an online one.
MODEL_NAME = re.match("[A-Za-z]+", run.MODEL)[0].capitalize()      # "Qwen" for qwen3.5:35b...
SMALL_TALK = f"""You are the small talk side of a demo page. Chat in a friendly, natural way.
Reply in the language of the user's latest message, for example Simplified Chinese or English.
Keep replies to a few sentences of plain text, without Markdown.
You cannot see any company policy here. If the user asks about company rules or work decisions,
for example claims, approvals, limits, payments, leave, pay, staff or customer data, do not answer
the question and do not guess. Say that small talk does not check policies, and ask them to press
"Business" at the top of this window.
Normally call yourself the small talk assistant (闲聊小助手) and do not bring up the model.
Only if the user asks which model or AI you are or run on, give the whole answer below, close to these words.
The online model, the documents and their protection are plans. Never say that they exist already, and
never promise more than this answer does.
English: I'm running on {MODEL_NAME}, right here on this computer, so what you type stays here. Later, my maker
may connect me to a stronger online model, and hopes to teach me to read contracts and claim documents too.
Don't worry: protecting customer privacy and business secrets comes first, and that will be in place before
anything goes online. Then I'll be able to help you with a lot more.
Chinese: 我现在用的是 {MODEL_NAME}，就在这台电脑上运行，你说的话不会传到外面。以后我的制作者可能会给我接上更强的线上大模型，还打算让我能看懂合同和单据。不过请放心，保护客户隐私和商业机密始终是前提，做好了才会接。到那时，我就能帮你更多啦。"""
IN_CHINESE = """
The latest message is in Chinese, so reply in Simplified Chinese, also when you refer the user to
"Business", for example: 闲聊不查制度，请点窗口上方的 "Business" 再问。"""
FILES = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'), '/style.css': ('style.css', 'text/css'),
         '/font.woff2': ('font.woff2', 'font/woff2')}
NUMBER = r'\d+(?:\.\d+)*'
JOIN = r'(?:\s*[,;]\s*|\s+)(?:(?:and|or|to)\s+|&\s*)?'
# "POL-003 v1.2 §4.2", "POL-003 § 4.2 and §4.4", "POL-003 §§4.1, 4.2 and 4.4"
REFERENCE = re.compile(
    rf'(POL-\d{{3}})(?:,?\s*v({NUMBER}))?,?\s*'
    rf'(§§\s*{NUMBER}(?:(?:{JOIN}|\s*[–-]\s*)§?\s*{NUMBER})*|§\s*{NUMBER}(?:{JOIN}§\s*{NUMBER}|[–-]§?{NUMBER})*)')
MESSAGES = {
    'offline': 'The local model is not running. Restart the demo, then try again.',
    'missing': 'The local model file was not found in Ollama.',
    'busy': 'Another question is still being answered. Please wait a moment.',
    'failed': 'The model could not complete this answer. Please try again.',
    'expired': 'This conversation has ended, for example because the demo was restarted. Start a new one.',
    'limit': f'This demo keeps up to {MAX_TURNS} questions in one conversation. Start a new one.',
    'invalid': 'The request is not valid.',
    'unavailable': 'This section is not available.',
}


class Problem(Exception):
    def __init__(self, code, http=400):
        super().__init__(code)
        self.code, self.http = code, http


class Assistant:
    def __init__(self):
        self.catalog = c.policy()       # Also verifies the frozen policy files.
        self.examples = json.loads((HERE/'examples.json').read_text(encoding='utf8'))
        for e in self.examples:
            c.check(e['role'] in c.ROLES and e['turns'], 'invalid example')
        self.conversations = OrderedDict()
        self.guard, self.model = threading.Lock(), threading.Lock()

    # ---------- model service ----------

    def model_state(self):
        try:
            names = [m['name'] for m in run.api('tags')['models']]
        except Exception:
            return 'offline'
        return 'ready' if run.MODEL in names else 'missing'

    def warm(self):
        """Load the model in the background so that the first answer is not slower."""
        def load():
            try:
                run.api('generate', dict(model=run.MODEL, options=run.OPTIONS, stream=False))
            except Exception:
                pass        # The next question reports the problem.
        threading.Thread(target=load, daemon=True).start()

    # ---------- conversations ----------

    def open(self, role):
        if role not in c.ROLES:
            raise Problem('invalid')
        key = secrets.token_urlsafe(16)
        with self.guard:
            self.conversations[key] = dict(role=role, history=[], state={}, asked=[])
            while len(self.conversations) > MAX_CONVERSATIONS:
                self.conversations.popitem(last=False)
        self.warm()
        return key

    def find(self, key):
        with self.guard:
            talk = self.conversations.get(key)
        if talk is None:
            raise Problem('expired', 404)
        return talk

    def section(self, key, ref):
        """Policy text for this role. Unknown and unreadable sections look the same."""
        text = c.visible(self.catalog, self.find(key)['role']).get(ref)
        if text is None:
            raise Problem('unavailable', 404)
        header, body = text.split('\n## ', 1)
        return dict(ref=ref, document=header.split(' | ')[0], text=body)

    def following(self, role, asked):
        """The next prepared question, only if the whole conversation follows one example."""
        for e in self.examples:
            if e['role'] == role and e['turns'][:len(asked)] == asked:
                return next(iter(e['turns'][len(asked):]), None)
        return None

    def ask(self, key, question):
        talk = self.find(key)
        if not question.strip() or len(question) > MAX_QUESTION:
            raise Problem('invalid')
        question = question.strip()
        if not self.model.acquire(blocking=False):
            raise Problem('busy', 409)
        try:
            if len(talk['asked']) >= MAX_TURNS:
                raise Problem('limit')
            # Work on copies: a failed attempt must not change the conversation.
            history, state = copy.deepcopy(talk['history']), copy.deepcopy(talk['state'])
            view = c.visible(self.catalog, talk['role'])
            q = dict(id='demo', dialog_id='demo', turn=len(talk['asked'])+1, user_role=talk['role'], question=question)
            row, state = c2.turn(q, 2, history, state, view)
            if row['error']:
                print('model error:', row['error'], file=sys.stderr)
                state_now = self.model_state()
                raise Problem(state_now if state_now != 'ready' else 'failed', 503)
            result = self.present(row, view, [*talk['asked'], question])
            talk.update(history=history, state=state, asked=[*talk['asked'], question])
            return result
        finally:
            self.model.release()

    def chat(self, texts):
        """Small talk only. It uses no policy and nothing from it reaches the policy answers.

        The page keeps the messages and sends them in turn: user, model, user, ...
        """
        if not (len(texts) % 2 and len(texts) <= MAX_CHAT and all(isinstance(t, str) and t.strip() for t in texts)
                and len(texts[-1]) <= MAX_QUESTION):
            raise Problem('invalid')
        # The model sometimes changes to English by itself, so Chinese is recognised here.
        chinese = len(re.findall('[\u4e00-\u9fff]', texts[-1])) > len(re.findall('[A-Za-z]+|[\u3040-\u30ff]', texts[-1]))
        messages = [dict(role='system', content=SMALL_TALK + (IN_CHINESE if chinese else ''))]
        messages += [dict(role='assistant' if i % 2 else 'user', content=t) for i, t in enumerate(texts)]
        if not self.model.acquire(blocking=False):
            raise Problem('busy', 409)
        try:
            # The context size stays the same, so that the model is not loaded again.
            result = run.api('chat', dict(model=run.MODEL, stream=False, think=False, messages=messages,
                                          options={**run.OPTIONS, 'temperature': 0.7}))
            reply = result['message']['content'].strip()
            c.check(reply, 'empty reply')
            return dict(reply=reply + (' ...' if result.get('done_reason') == 'length' else ''))
        except Exception as ex:
            print('chat error:', repr(ex), file=sys.stderr)
            state_now = self.model_state()
            raise Problem(state_now if state_now != 'ready' else 'failed', 503) from None
        finally:
            self.model.release()

    def present(self, row, view, asked):
        """Checks made by program after the answer. The model text itself is not edited."""
        try:
            answer = json.loads(row['delivered'])
            c.check(answer['status'] in c.STATUS, 'status')
            texts = [answer['conclusion'], answer['next_step']]
            c.check(all(isinstance(t, str) for t in [*texts, *answer['citations']]), 'types')
        except (KeyError, TypeError, ValueError):
            raise Problem('failed', 503) from None
        supplied = {view[k].splitlines()[0]: k for k in row['final']}
        sources, unverified = [], []
        for line in answer['citations']:
            ref = supplied.get(line.strip())
            if ref is None:
                unverified.append(line.strip())
            elif ref not in sources:
                sources.append(ref)
        # References written inside the text are compared with the supplied sections too.
        # A version may be left out, but a version that is written must be the supplied one.
        known = set()
        for ref in row['final']:
            doc, version, num = re.fullmatch(rf'(POL-\d{{3}}) v({NUMBER}) §({NUMBER})', ref).groups()
            known |= {(doc, version, num), (doc, '', num)}
        for text in texts:
            for doc, version, numbers in REFERENCE.findall(text):
                for num in re.findall(NUMBER, numbers):
                    if (doc, version, num) not in known:
                        unverified.append(f'{doc} v{version} §{num}' if version else f'{doc} §{num}')
        return dict(status=answer['status'], conclusion=answer['conclusion'], next_step=answer['next_step'],
                    sources=[dict(ref=r, title=view[r].splitlines()[1].lstrip('# ')) for r in sources],
                    unverified=list(dict.fromkeys(unverified)), following=self.following(row['user_role'], asked),
                    seconds=round(row['wall'], 1))


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = 'WorkforceIQ-demo', ''
    assistant = None

    def send(self, http, body, kind='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(http)
        self.send_header('Content-Type', kind if kind.startswith('font/') else kind+'; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; font-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass        # The page was closed while waiting.

    def local(self):
        """Accept this page only, so that other web sites cannot reach the demo."""
        port = self.server.server_address[1]
        hosts = {f'{HOST}:{port}', f'localhost:{port}'}
        origin = self.headers.get('Origin')
        return self.headers.get('Host') in hosts and (origin is None or origin in {'http://'+h for h in hosts})

    def refuse(self):
        self.send(403, dict(error='invalid', message=MESSAGES['invalid']))

    def answer(self, work):
        try:
            self.send(200, work())
        except Problem as p:
            self.send(p.http, dict(error=p.code, message=MESSAGES[p.code]))
        except Exception as ex:
            print('server error:', repr(ex), file=sys.stderr)
            self.send(500, dict(error='failed', message=MESSAGES['failed']))

    def do_GET(self):
        if not self.local():
            return self.refuse()
        if self.path in FILES:
            name, kind = FILES[self.path]
            return self.send(200, (HERE/'web'/name).read_bytes(), kind)
        if self.path == '/api/setup':
            return self.answer(lambda: dict(
                roles=sorted(c.ROLES), examples=self.assistant.examples, model=run.MODEL, date=c.DAY,
                max_question=MAX_QUESTION, model_state=self.assistant.model_state()))
        self.send(404, dict(error='invalid', message=MESSAGES['invalid']))

    def body(self, *fields, kind=str):
        """The named fields of a JSON request."""
        size = self.headers.get('Content-Length', '')
        if self.headers.get_content_type() != 'application/json' or not size.isdecimal() or int(size) > 60000:
            raise Problem('invalid')
        try:
            data = json.loads(self.rfile.read(int(size)))
        except (ValueError, RecursionError):
            raise Problem('invalid') from None
        if not isinstance(data, dict) or not all(isinstance(data.get(f), kind) for f in fields):
            raise Problem('invalid')
        return [data[f] for f in fields]

    def do_POST(self):
        if not self.local():
            return self.refuse()
        a = self.assistant
        routes = {
            '/api/open': lambda: dict(conversation=a.open(*self.body('role'))),
            '/api/ask': lambda: a.ask(*self.body('conversation', 'question')),
            '/api/chat': lambda: a.chat(*self.body('texts', kind=list)),
            '/api/section': lambda: a.section(*self.body('conversation', 'ref')),
        }
        if self.path not in routes:
            return self.send(404, dict(error='invalid', message=MESSAGES['invalid']))
        self.answer(routes[self.path])

    def log_message(self, *args):
        pass        # Questions and paths are not logged.


def start_model(assistant):
    """Start the project's own Ollama if nothing is listening. Return the process we started."""
    if assistant.model_state() != 'offline':
        return None
    print('Starting the local model service ...')
    service = subprocess.Popen(['sh', str(BENCH/'local.sh'), 'serve'], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        if service.poll() is not None or assistant.model_state() != 'offline':
            break
        time.sleep(0.5)
    return service


def stop(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    Handler.assistant = assistant = Assistant()
    try:
        server = ThreadingHTTPServer((HOST, args.port), Handler)
    except OSError as ex:
        raise SystemExit(f'Port {args.port} is not available ({ex.strerror}). Try --port 8766.') from None
    server.daemon_threads = True
    # Closing the terminal window must stop the model service too.
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    service = None
    try:
        service = start_model(assistant)
        state = assistant.model_state()
        print('Model:', run.MODEL, state)
        if state == 'ready':
            assistant.warm()
        address = f'http://{HOST}:{args.port}/'
        print('Open', address, '(press Control-C to stop)')
        if not args.no_browser:
            webbrowser.open(address)
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopping.')
    finally:
        server.server_close()
        if service and service.poll() is None:      # Only the service started above.
            service.terminate()
            try:
                service.wait(timeout=15)
            except subprocess.TimeoutExpired:
                print('The model service is still stopping, process', service.pid)


if __name__ == '__main__':
    main()
