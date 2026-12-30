"""A pretend eSCL scanner for trying the Scan window by hand without a real device (docs/design/eyes.md, 1).

Python standard library only, so any Python runs it (also the one inside StarkLLM's engine folder):

    python escl_mock_server.py --port 8765 [--pages 3] [--empty-feeder] [--jam]

It answers on 127.0.0.1 only: flatbed (one page) and a two-sided feeder (--pages sheets, both sides), as PDF pages with
an invented test letter. The engine refuses scanners on this PC unless it was started with
STARKLLM_SCANNER_ON_THIS_PC=1 (a switch for such tests); then add the scanner with the address 127.0.0.1 and the port.
Every request is printed, so the tester can see what the app asked.
"""
import argparse
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NS = ('xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03" '
      'xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm"')
PROFILE = ("<scan:SettingProfiles><scan:SettingProfile><scan:ColorModes><scan:ColorMode>Grayscale8</scan:ColorMode>"
           "<scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes><scan:DocumentFormats>"
           "<pwg:DocumentFormat>application/pdf</pwg:DocumentFormat></scan:DocumentFormats><scan:SupportedResolutions>"
           "<scan:DiscreteResolutions><scan:DiscreteResolution><scan:XResolution>300</scan:XResolution>"
           "<scan:YResolution>300</scan:YResolution></scan:DiscreteResolution></scan:DiscreteResolutions>"
           "</scan:SupportedResolutions></scan:SettingProfile></scan:SettingProfiles>")
SIZE = "<scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>3508</scan:MaxHeight>"
CAPS = (f'<?xml version="1.0" encoding="UTF-8"?><scan:ScannerCapabilities {NS}><pwg:Version>2.63</pwg:Version>'
        "<pwg:MakeAndModel>Test Scanner (pretend)</pwg:MakeAndModel><scan:UUID>00000000-0000-4000-8000-00000000e5c1</scan:UUID>"
        f"<scan:Platen><scan:PlatenInputCaps>{SIZE}{PROFILE}</scan:PlatenInputCaps></scan:Platen>"
        f"<scan:Adf><scan:AdfSimplexInputCaps>{SIZE}{PROFILE}</scan:AdfSimplexInputCaps><scan:AdfDuplexInputCaps>{SIZE}"
        f"{PROFILE}</scan:AdfDuplexInputCaps></scan:Adf></scan:ScannerCapabilities>")
LINES = ["Muster Hausverwaltung GmbH", "Beispielweg 1, 12345 Musterstadt", "", "Test letter for the Scan window",
         "Nebenkostenabrechnung 2026", "Nachzahlung: 123,45 EUR, faellig am 31.01.2027", "", "Page {n}"]


def pdf_page(n: int) -> bytes:
    """One A4 page with a few lines of an invented letter, as a small PDF."""
    text = "BT /F1 16 Tf 72 760 Td 22 TL " + " ".join(
        f"({line.format(n=n)}) Tj T*" for line in LINES) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


class Scanner:
    def __init__(self, pages: int, empty: bool, jam: bool):
        self.pages, self.empty, self.jam = pages, empty, jam
        self.jobs, self.next, self.lock = {}, 0, threading.Lock()

    def status(self) -> bytes:
        feeder = "ScannerAdfJam" if self.jam else ("ScannerAdfEmpty" if self.empty else "ScannerAdfLoaded")
        return (f'<?xml version="1.0" encoding="UTF-8"?><scan:ScannerStatus {NS}><pwg:Version>2.63</pwg:Version>'
                f"<pwg:State>Idle</pwg:State><scan:AdfState>{feeder}</scan:AdfState></scan:ScannerStatus>").encode()

    def new_job(self, settings: str):
        feeder = "<pwg:InputSource>Feeder" in settings
        if feeder and self.jam:
            return None
        count = (0 if self.empty else self.pages * (2 if "<scan:Duplex>true" in settings else 1)) if feeder else 1
        with self.lock:
            self.next += 1
            self.jobs[str(self.next)] = [pdf_page(i + 1) for i in range(count)]
            return str(self.next)


def handler(scanner: Scanner):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body=b"", kind="text/xml", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/eSCL/ScannerCapabilities":
                return self._send(200, CAPS.encode())
            if self.path == "/eSCL/ScannerStatus":
                return self._send(200, scanner.status())
            m = re.fullmatch(r"/eSCL/ScanJobs/(\d+)/NextDocument", self.path)
            pages = scanner.jobs.get(m.group(1)) if m else None
            if not pages:
                return self._send(404)
            return self._send(200, pages.pop(0), "application/pdf")

        def do_POST(self):
            settings = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
            if self.path != "/eSCL/ScanJobs":
                return self._send(404)
            job = scanner.new_job(settings)
            if job is None:
                return self._send(503)
            return self._send(201, extra={"Location": f"/eSCL/ScanJobs/{job}"})

        def do_DELETE(self):
            scanner.jobs.pop(self.path.rsplit("/", 1)[-1], None)
            self._send(200)
    return Handler


def main(argv=None):
    p = argparse.ArgumentParser(description="A pretend eSCL scanner on 127.0.0.1 for trying the Scan window.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--pages", type=int, default=3, help="sheets in the feeder")
    p.add_argument("--empty-feeder", action="store_true")
    p.add_argument("--jam", action="store_true")
    a = p.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler(Scanner(a.pages, a.empty_feeder, a.jam)))
    print(f"Pretend scanner at http://127.0.0.1:{a.port}/eSCL (Ctrl+C ends it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
