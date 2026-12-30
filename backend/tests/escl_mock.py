"""A small eSCL scanner on 127.0.0.1 for the tests (no network, no real device).

MockScanner(feeder_pages=3, duplex=True, busy=2, ...) starts it in a thread; .scanner() gives the escl_client.Scanner
for it. It records the ScanSettings it received (.settings) and the requests (.requests). Behaviour switches:
* busy: the first N NextDocument requests answer 503 (page not ready);
* feeder_state: "loaded", "empty" (no page, status ScannerAdfEmpty), "jam" (the job is refused, status ScannerAdfJam);
* job_location: the Location the ScanJobs answer gives (another device, to test that it is refused);
* redirect_caps: the capabilities answer is a redirect;
* doctype: the capabilities answer carries a document type declaration;
* page_bytes: size of each page (to test the limit).
"""
import io
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

from app.services.escl_client import Scanner

CAPS = """<?xml version="1.0" encoding="UTF-8"?>
<scan:ScannerCapabilities xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03"
    xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm">
  <pwg:Version>2.63</pwg:Version>
  <pwg:MakeAndModel>Mock ScanJet 1000</pwg:MakeAndModel>
  <scan:UUID>4509A320-00A0-008F-00B6-00559A327D32</scan:UUID>
  <scan:Platen><scan:PlatenInputCaps>
    <scan:MinWidth>16</scan:MinWidth><scan:MaxWidth>2550</scan:MaxWidth>
    <scan:MinHeight>16</scan:MinHeight><scan:MaxHeight>3508</scan:MaxHeight>
    <scan:SettingProfiles><scan:SettingProfile>
      <scan:ColorModes><scan:ColorMode>BlackAndWhite1</scan:ColorMode><scan:ColorMode>Grayscale8</scan:ColorMode>
        <scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes>
      <scan:DocumentFormats><pwg:DocumentFormat>application/pdf</pwg:DocumentFormat>
        <pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat><scan:DocumentFormatExt>image/jpeg</scan:DocumentFormatExt>
      </scan:DocumentFormats>
      <scan:SupportedResolutions><scan:DiscreteResolutions>
        <scan:DiscreteResolution><scan:XResolution>75</scan:XResolution><scan:YResolution>75</scan:YResolution></scan:DiscreteResolution>
        <scan:DiscreteResolution><scan:XResolution>200</scan:XResolution><scan:YResolution>200</scan:YResolution></scan:DiscreteResolution>
        <scan:DiscreteResolution><scan:XResolution>600</scan:XResolution><scan:YResolution>600</scan:YResolution></scan:DiscreteResolution>
      </scan:DiscreteResolutions></scan:SupportedResolutions>
    </scan:SettingProfile></scan:SettingProfiles>
  </scan:PlatenInputCaps></scan:Platen>
  {adf}
</scan:ScannerCapabilities>"""

ADF = """<scan:Adf>
    <scan:AdfSimplexInputCaps>
      <scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>4200</scan:MaxHeight>
      <scan:SettingProfiles><scan:SettingProfile>
        <scan:ColorModes><scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes>
        <scan:DocumentFormats><pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat></scan:DocumentFormats>
        <scan:SupportedResolutions><scan:DiscreteResolutions>
          <scan:DiscreteResolution><scan:XResolution>300</scan:XResolution><scan:YResolution>300</scan:YResolution></scan:DiscreteResolution>
        </scan:DiscreteResolutions></scan:SupportedResolutions>
      </scan:SettingProfile></scan:SettingProfiles>
    </scan:AdfSimplexInputCaps>
    {duplex}
  </scan:Adf>"""

STATUS = """<?xml version="1.0" encoding="UTF-8"?>
<scan:ScannerStatus xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03"
    xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm">
  <pwg:Version>2.63</pwg:Version><pwg:State>{state}</pwg:State>{adf}
</scan:ScannerStatus>"""

FEEDER_STATE = {"loaded": "ScannerAdfLoaded", "empty": "ScannerAdfEmpty", "jam": "ScannerAdfJam"}


def jpeg(shade: int = 230, size=(85, 110)) -> bytes:
    out = io.BytesIO()
    Image.new("L", size, shade).save(out, "JPEG")
    return out.getvalue()


class MockScanner:
    def __init__(self, *, feeder: bool = True, feeder_pages: int = 3, duplex: bool = True, busy: int = 0,
                 feeder_state: str = "loaded", job_location: str = "", redirect_caps: bool = False,
                 doctype: bool = False, page_bytes: int = 0):
        self.feeder, self.feeder_pages, self.duplex, self.busy = feeder, feeder_pages, duplex, busy
        self.feeder_state, self.job_location, self.redirect_caps = feeder_state, job_location, redirect_caps
        self.doctype, self.page_bytes = doctype, page_bytes
        self.settings, self.requests, self.cancelled = [], [], []
        self.jobs = {}
        self._next = 0
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body=b"", headers=None):
                self.send_response(code)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                mock.requests.append(("GET", self.path))
                mock.get(self)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                mock.requests.append(("POST", self.path))
                mock.post(self, body)

            def do_DELETE(self):
                mock.requests.append(("DELETE", self.path))
                mock.cancelled.append(self.path)
                self._send(200)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def scanner(self) -> Scanner:
        return Scanner(host="127.0.0.1", port=self.port, rs="eSCL")

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    # --- answers -------------------------------------------------------------------------------------------
    def caps(self) -> bytes:
        adf = ADF.format(duplex="<scan:AdfDuplexInputCaps/>" if self.duplex else "") if self.feeder else ""
        text = CAPS.format(adf=adf)
        if self.doctype:
            text = text.replace("?>", '?><!DOCTYPE x [<!ENTITY a "aaaa">]>', 1)
        return text.encode()

    def status(self) -> bytes:
        adf = f"<scan:AdfState>{FEEDER_STATE[self.feeder_state]}</scan:AdfState>" if self.feeder else ""
        return STATUS.format(state="Idle", adf=adf).encode()

    def get(self, h):
        if h.path == "/eSCL/ScannerCapabilities":
            if self.redirect_caps:
                return h._send(302, headers={"Location": "http://192.0.2.1/eSCL/ScannerCapabilities"})
            return h._send(200, self.caps(), {"Content-Type": "text/xml"})
        if h.path == "/eSCL/ScannerStatus":
            return h._send(200, self.status(), {"Content-Type": "text/xml"})
        m = re.fullmatch(r"/eSCL/ScanJobs/(\d+)/NextDocument", h.path)
        if m and m.group(1) in self.jobs:
            if self.busy > 0:
                self.busy -= 1
                return h._send(503)
            left = self.jobs[m.group(1)]
            if not left:
                return h._send(404)
            self.jobs[m.group(1)] = left[1:]
            return h._send(200, left[0], {"Content-Type": "image/jpeg"})
        return h._send(404)

    def post(self, h, body: bytes):
        if h.path != "/eSCL/ScanJobs":
            return h._send(404)
        self.settings.append(body.decode())
        if self.feeder_state == "jam" and "Feeder" in self.settings[-1]:
            return h._send(503)
        self._next += 1
        job = str(self._next)
        if "<pwg:InputSource>Feeder" in self.settings[-1]:
            count = 0 if self.feeder_state == "empty" else self.feeder_pages * (2 if "<scan:Duplex>true" in self.settings[-1] else 1)
        else:
            count = 1
        page = (b"\xff\xd8" + b"x" * self.page_bytes) if self.page_bytes else jpeg()
        self.jobs[job] = [page] * count
        return h._send(201, headers={"Location": self.job_location or f"/eSCL/ScanJobs/{job}"})
