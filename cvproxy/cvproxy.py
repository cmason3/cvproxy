#!/usr/bin/env python3

# CVProxy - CloudVision Proxy
# Copyright (c) 2026-2027 Chris Mason <chris@netnix.org>
#
# Permission to use, copy, modify, and distribute this software for any
# purpose with or without fee is hereby granted, provided that the above
# copyright notice and this permission notice appear in all copies.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
# WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
# MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
# ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
# WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
# ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
# OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

import asyncio, io, os, sys, socket, signal, re, jsonschema, base64, threading
import argparse, urllib3, time, tempfile, json, logging, datetime, dataclasses
from http.server import HTTPServer, BaseHTTPRequestHandler, HTTPStatus

from pyavd._cv.client import CVClient
from pyavd._cv.workflows.deploy_to_cv import deploy_to_cv
from pyavd._cv.workflows.models import CloudVision, CVDevice, AvdDevice, CVEosConfig, CVDeviceTag, CVChangeControl, CVDeviceDeployment

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.getLogger().setLevel(logging.ERROR)

__version__ = '1.6.5'

schema = {
  'unevaluatedProperties': False,
  'required': ['devices', 'cv_server', 'cv_token'],
  'properties': {
    'devices': {
      'minProperties': 1,
      'unevaluatedProperties': False,
      'patternProperties': {
        r'^[a-z][a-z0-9_.-]*$': {
          'unevaluatedProperties': False,
          'required': ['configlet'],
          'properties': {
            'serial_number': { 'type': 'string', 'pattern': r'^[A-Z][A-Z0-9]{10}$' },
            'configlet': { 'type': 'string', 'pattern': r'^(?=(.{4})+$)[A-Za-z0-9+/-]+={0,2}$' },
            'tags': {
              'minProperties': 1,
              'additionalProperties': { 'type': 'string' }
            }
          }
        }
      }
    },
    'cv_server': { 'type': 'string', 'pattern': r'\S+' },
    'cv_token': { 'type': 'string', 'pattern': r'\S+' },
    'cv_change_control_name': { 'type': 'string', 'pattern': r'\S+' },
    'cv_delete_workspace': { 'type': 'boolean' },
    'cv_strict_tags': { 'type': 'boolean' }
  }
}

llock = threading.RLock()

async def deploy(cv, device_deployments, change_control=False, strict_tags=False, delete_workspace=False):
  r = await deploy_to_cv(change_control=change_control, cloudvision=cv, device_deployments=device_deployments, strict_tags=strict_tags)

  if delete_workspace and r.workspace.id and r.workspace.state == 'submitted':
    async with CVClient(servers=cv.servers, token=cv.token, username=cv.username, password=cv.password, verify_certs=cv.verify_certs) as cv_client:
      await cv_client.delete_workspace(workspace_id=r.workspace.id)

  return r

class CVProxyRequest(BaseHTTPRequestHandler):
  server_version = 'CVProxy/' + __version__
  protocol_version = 'HTTP/1.1'

  def log_message(self, format, *args):
    remote_addr = self.address_string()
    status = int(args[1])

    if status >= 400:
      status = f'\033[31m{status}\033[0m'
    elif self.status == 'error':
      status = f'\033[33m{status}\033[0m'
    else:
      status = f'\033[32m{status}\033[0m'

    if self.args.xff and 'X-Forwarded-For' in self.headers:
      remote_addr = self.headers["X-Forwarded-For"]

    log(f'[{remote_addr}] [{status}] {self.command} {self.path} {self.request_version}', self.args.logfile)

  def send_r(self, ctype, code, body):
    self.send_response(code)
    self.send_header('Content-Type', ctype)
    self.send_header('Content-Length', len(body))
    self.send_header('Connection', 'close')
    self.end_headers()
    self.wfile.write(body.encode('utf-8'))

  def do_POST(self):
    self.status = None

    try:
      device_deployments = []
      tmp_files = []

      if 'Content-Length' in self.headers:
        postdata = self.rfile.read(int(self.headers['Content-Length']))

        if self.headers['Content-Type'] == 'application/json':
          data = json.loads(postdata.decode('utf-8'))

          jsonschema.validate(instance=data, schema=schema)

          cloudvision = CloudVision(
            servers = [data['cv_server']],
            token = data['cv_token'],
            username = None,
            password = None,
            verify_certs = False,
            proxy_host = None,
            proxy_port = None,
            proxy_username = None,
            proxy_password = None
          )

          change_control = CVChangeControl(
            name = data.get('cv_change_control_name')
          )

          for device in data['devices']:
            #device_object = CVDevice(hostname=device, serial_number=data['devices'][device].get('serial_number'))
            device_object = CVDevice(avd_device=AvdDevice(hostname=device, serial_number=data['devices'][device].get('serial_number')))
            device_tags = []

            if 'tags' in data['devices'][device]:
              for tag in data['devices'][device]['tags']:
                device_tags.append(CVDeviceTag(label=tag, value=data['devices'][device]['tags'][tag], device=device_object))

            with tempfile.NamedTemporaryFile(delete=False) as tmp:
              tmp.write(base64.b64decode(data['devices'][device]['configlet'], validate=True))
              eos_config = CVEosConfig(file=tmp.name, device=device_object, configlet_name=f'AVD-{device}')
              device_deployments.append(CVDeviceDeployment(device=device_object, eos_config=eos_config, device_tags=device_tags, interface_tags=[]))
              tmp_files.append(tmp.name)

          r = asyncio.run(deploy(cloudvision, device_deployments, change_control, strict_tags=data.get('cv_strict_tags'), delete_workspace=data.get('cv_delete_workspace')))

          if r.failed:
            r.errors = [str(error) for error in r.errors]
            response = { 'status': 'error', 'errors': dataclasses.asdict(r)['errors'] }

          else:
            if r.workspace.change_control_id is not None:
              response = { 'status': 'ok', 'change_control': r.change_control.name }
            else:
              response = { 'status': 'ok' }

          r = ['application/json', 200, json.dumps(response, indent=2)]

        else:
          r = ['text/plain', 415, f'415 {HTTPStatus(415).phrase}']

      else:
        r = ['text/plain', 400, f'400 {HTTPStatus(400).phrase}']

    except jsonschema.ValidationError as e:
      response = { 'status': 'error', 'errors': [f'{type(e).__name__}: {e.message}'] }
      r = ['application/json', 200, json.dumps(response, indent=2)]

    except Exception as e:
      response = { 'status': 'error', 'errors': [f'{type(e).__name__}: {e}'] }
      r = ['application/json', 200, json.dumps(response, indent=2)]

    finally:
      for f in tmp_files:
        os.remove(f)

    if r[0] == 'application/json':
      self.status = response['status']

    self.send_r(*r)

  def send_error(self, code, message=None, explain=None):
    self.send_r('text/plain', code, f'{code} {code.phrase}')

class CVProxyThread(threading.Thread):
  def __init__(self, s, args):
    threading.Thread.__init__(self)
    self.s = s
    self.args = args
    self.daemon = True
    self.start()

  def run(self):
    httpd = HTTPServer((self.args.l, self.args.p), CVProxyRequest, False)
    httpd.socket = self.s
    httpd.server_bind = self.server_close = lambda self: None
    httpd.RequestHandlerClass.args = self.args
    httpd.serve_forever()

def log(t, logfile):
  timestamp = datetime.datetime.now().strftime('%b %d %H:%M:%S.%f')[:19]

  with llock:
    if os.getenv('JOURNAL_STREAM'):
      print(re.sub(r'\033\[(?:(?:[01];)?[0-9][0-9]|0)m', '', t))
    else:
      print(f'[{timestamp}] {t}')

    if logfile is not None:
      try:
        with open(logfile, 'at') as f:
          f.write(f"[{timestamp}] {re.sub(r'\033\[(?:(?:[01];)?[0-9][0-9]|0)m', '', t)}\n")

      except Exception as e:
        print(f'[{timestamp}] {e}')

def main(flag=[0], n_threads=4):
  try:
    if not os.getenv('JOURNAL_STREAM'):
      print(f'CVProxy v{__version__} - CloudVision Proxy')
      print('Copyright (c) 2026-2027 Chris Mason <chris@netnix.org>\n')

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-s', action='store_true', required=True)
    parser.add_argument('-l', metavar='<address>', default='127.0.0.1', type=str)
    parser.add_argument('-p', metavar='<port>', default=8080, type=int)
    parser.add_argument('-xff', action='store_true', default=False)
    parser.add_argument('-logfile', metavar='<logfile>', type=str, default=None)
    args = parser.parse_args()

    def signal_handler(*args):
      flag[0] = 2

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    log(f'Starting CVProxy (PID is {os.getpid()}) on http://{args.l}:{args.p}...', args.logfile)

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((args.l, args.p))
    s.listen()

    flag[0] = 1

    for i in range(n_threads):
      CVProxyThread(s, args)

    while flag[0] < 2:
      time.sleep(0.1)

    log('Terminating CVProxy...', args.logfile)

  except Exception as e:
    tb = e.__traceback__
    stack = []

    while tb is not None:
      stack.append([tb.tb_frame.f_code.co_filename, tb.tb_frame.f_code.co_name, tb.tb_lineno])
      tb = tb.tb_next

    srcfile = os.path.basename(stack[0][0]).replace('__init__', 'cvproxy')
    print(f'Error[{srcfile}:{stack[0][2]}]: {type(e).__name__}: {e}', file=sys.stderr)

  finally:
    if flag[0] > 0:
      s.close()


if __name__ == '__main__':
  main()
