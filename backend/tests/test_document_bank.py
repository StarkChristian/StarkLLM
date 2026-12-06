"""The document bank, step one (the core on the PC): country packs as data, recognising a kind only when sure,
everything encrypted with the bank's own key, the lock, export only on purpose, and that nothing else in the app can
reach it: not the search, not the chat's index, not the interface for other programs, not a tool server, not a phone.
"""
import copy
import json
import os
import re
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import docbank as bank_api
from app.api import protection as protection_api
from app.api.auth import PHONE_KIND, create_access_token, get_password_hash, password_tag
from app.core import crypto
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.db.session import SessionLocal, engine
from app.main import app
from app.services import connections_service, docbank_kinds as kinds, docbank_store as store, vault
from app.services.rag_service import rag_service

client = TestClient(app)
API = "/api/v1/docbank"
ROOT = Path(__file__).resolve().parents[2]

# made up for the tests; each is looked for on disk afterwards
TITLE = "Sentinel-Titel-" + uuid.uuid4().hex
NUMBER = "C01X" + uuid.uuid4().hex[:5].upper()
FILE_MARK = b"sentinel-file-bytes-" + uuid.uuid4().hex.encode()
FILE_NAME = "sentinel-name-" + uuid.uuid4().hex[:10] + ".pdf"
PDF = b"%PDF-1.4\n" + FILE_MARK + b"\n%%EOF"

PAYSLIP = """Rheinwerk Logistik GmbH
Entgeltabrechnung
Abrechnungsmonat 10/2026
Personalnummer 00417
Gesamtbrutto 3.412,00 EUR
Auszahlungsbetrag 2.241,18 EUR"""

TAX_ID = """Bundeszentralamt für Steuern
Zuteilung der Identifikationsnummer nach § 139b der Abgabenordnung
Sehr geehrte Frau Beispiel,
Ihre steuerliche Identifikationsnummer lautet: 12 345 678 901
Bitte bewahren Sie dieses Schreiben auf."""

PASSPORT = """BUNDESREPUBLIK DEUTSCHLAND
REISEPASS PASSPORT PASSEPORT
Typ/Type P  Code D
Gültig bis/Date of expiry/Date d'expiration 14.03.2031
P<D<<BEISPIEL<<ERIKA<<<<<<<<<<<<<<<<<<<<<<<<<"""

NATIONAL_CARD = """جمهوری اسلامی ایران
کارت ملی
شماره ملی: ۰۰۱۲۳۴۵۶۷۸
نام: نمونه
تاریخ تولد: ۱۳۶۵/۰۲/۱۴"""

ONLY_MENTIONS = """Bürgeramt Rheinstadt
Terminbestätigung
Bitte bringen Sie zu Ihrem Termin Ihren Personalausweis oder Reisepass und eine Meldebescheinigung mit."""

REMINDER = """Stadtwerke Rheinstadt
Zahlungserinnerung
Bitte überweisen Sie 96,00 EUR bis zum 20.12.2026."""


# --- country packs ---------------------------------------------------------------------------------------------------

def test_packs_load_and_are_complete():
    packs = kinds.load_packs()
    assert {"common", "de", "ir"} <= set(packs)
    assert packs["de"]["country"] == "DE" and packs["ir"]["country"] == "IR" and packs["ir"]["calendar"] == "solar_hijri"
    assert len(packs["de"]["kinds"]) == 15 and len(packs["common"]["kinds"]) == 5
    for pack in packs.values():
        for k in pack["kinds"]:
            assert set(kinds.LANGUAGES) <= set(k["names"]), k["id"]
            assert all(str(k["names"][lang]).strip() for lang in kinds.LANGUAGES), k["id"]
    # every kind with an end of validity reminds, 90 and 30 days before unless its pack says otherwise
    assert kinds.remind_days(kinds.kind("de.id_card")) == [90, 30]
    assert kinds.remind_days(kinds.kind("de.passport")) == [180, 90, 30]
    assert kinds.remind_days(kinds.kind("de.tax_id")) == []


def test_persian_texts_follow_the_house_spelling():
    raw = "".join((Path(kinds.PACK_DIR) / f).read_text(encoding="utf-8") for f in os.listdir(kinds.PACK_DIR))
    assert "رایانهٔ" not in raw and "رایانه‌ی" not in raw


def test_a_broken_pack_is_refused(tmp_path):
    good = kinds.load_packs()
    fields = good["common"]["fields"]

    def broken(change):
        pack = copy.deepcopy(good["de"])
        change(pack)
        with pytest.raises(kinds.PackError):
            kinds.check_pack(pack, fields)

    broken(lambda p: p["kinds"][0]["names"].pop("ja"))                              # a language is missing
    broken(lambda p: p["kinds"][0]["fields"][0].update(type="money"))               # unknown field type
    broken(lambda p: p["kinds"][0]["fields"][0].update(pattern="^[0-9"))            # pattern does not compile
    broken(lambda p: p["kinds"][0].update(expires="number"))                        # expiry must be a date field
    broken(lambda p: p["kinds"][1].update(id=p["kinds"][0]["id"]))                  # the same id twice
    broken(lambda p: p["kinds"][0].update(detect={"rules": [{}]}))                  # a rule that fits everything
    broken(lambda p: p["kinds"][0]["fields"].append({"id": "no_such_field", "type": "text"}))
    # a new country is a file, nothing else
    for name in ("common", "de"):
        (tmp_path / f"{name}.json").write_text(json.dumps(good[name]), encoding="utf-8")
    at = copy.deepcopy(good["de"])
    at["pack"], at["country"] = "at", "AT"
    for k in at["kinds"]:
        k["id"] = "at." + k["id"].split(".", 1)[1]
    (tmp_path / "at.json").write_text(json.dumps(at), encoding="utf-8")
    assert set(kinds.load_packs(str(tmp_path))) == {"common", "de", "at"}
    (tmp_path / "xx.json").write_text(json.dumps(at), encoding="utf-8")             # file name and code differ
    with pytest.raises(kinds.PackError):
        kinds.load_packs(str(tmp_path))


def test_names_come_in_the_language_of_the_app():
    fa = {p["pack"]: p for p in kinds.catalogue("fa")}
    passport = next(k for k in fa["de"]["kinds"] if k["id"] == "de.passport")
    assert passport["name"] == "گذرنامه" and passport["expires"] == "expires"
    assert next(f for f in passport["fields"] if f["id"] == "expires")["name"] == "تاریخ پایان اعتبار"
    assert next(k for k in kinds.catalogue("xx")[0]["kinds"])["name"]                 # unknown language: English
    off = {p["pack"]: p["enabled"] for p in kinds.catalogue("en", enabled=["de"])}
    assert off == {"common": True, "de": True, "ir": False}


def test_number_patterns_and_dates():
    tax = kinds.kind("de.tax_id")
    assert kinds.clean_fields(tax, {"number": "12 345 678 901"}) == {"number": "12345678901"}
    for bad in ("1234567890", "123456789012", "1234567890A"):
        with pytest.raises(ValueError):
            kinds.clean_fields(tax, {"number": bad})
    with pytest.raises(ValueError):
        kinds.clean_fields(tax, {})                                                    # the number is required
    card = kinds.kind("ir.national_card")
    assert kinds.clean_fields(card, {"number": "۰۰۱۲۳۴۵۶۷۸"})["number"] == "0012345678"
    with pytest.raises(ValueError):
        kinds.clean_fields(card, {"number": "123456789"})
    assert kinds.parse_date("09.04.2031") == "2031-04-09" and kinds.parse_date("2031-04-09") == "2031-04-09"
    assert kinds.parse_date("sh:1405-09-11") == "2026-12-02"                         # 11 Azar 1405
    assert kinds.parse_date("sh:1403-12-30") == "2025-03-20"                         # the last day of a leap year
    assert kinds.parse_date("sh:1404-12-30") is None                                 # 1404 has 29 days in Esfand
    assert kinds.parse_date("31.02.2030") is None and kinds.parse_date("soon") is None
    passport = kinds.kind("de.passport")
    assert kinds.clean_fields(passport, {"expires": "14.03.2031", "unknown": "x"}) == {"expires": "2031-03-14"}
    with pytest.raises(ValueError):
        kinds.clean_fields(passport, {"expires": "next year"})
    today = date(2026, 12, 2)
    state = lambda days: kinds.expiry_state(kinds.kind("de.id_card"), (today + timedelta(days=days)).isoformat(), today)["state"]
    assert [state(-1), state(0), state(90), state(91)] == ["expired", "soon", "soon", "valid"]
    assert kinds.expiry_state(kinds.kind("de.id_card"), None, today) is None


def test_a_kind_is_named_only_when_the_app_is_sure():
    hit = kinds.recognise(PAYSLIP)
    assert hit["kind"] == "de.payslip" and hit["country"] == "DE" and hit["fields"]["period"] == "10/2026"
    hit = kinds.recognise(TAX_ID)
    assert hit["kind"] == "de.tax_id" and hit["fields"] == {"number": "12345678901"}
    hit = kinds.recognise(PASSPORT)
    assert hit["kind"] == "de.passport" and hit["fields"]["expires"] == "2031-03-14"
    hit = kinds.recognise(NATIONAL_CARD)
    assert hit["kind"] == "ir.national_card" and hit["fields"]["number"] == "0012345678"
    # a letter that only mentions a passport, a payment reminder, an empty page: silence
    assert kinds.recognise(ONLY_MENTIONS) is None
    assert kinds.recognise(REMINDER) is None
    assert kinds.recognise("") is None and kinds.recognise("   \n ") is None
    # two kinds fit: not sure, so no question
    assert kinds.recognise(PAYSLIP + "\n" + PASSPORT) is None
    # "do not ask again for this kind", and a country that is switched off
    assert kinds.recognise(PAYSLIP, muted=["de.payslip"]) is None
    assert kinds.recognise(PAYSLIP, enabled=["ir"]) is None
    assert kinds.recognise(NATIONAL_CARD, enabled=["de"]) is None
    assert kinds.recognise(NATIONAL_CARD, enabled=["ir"])["kind"] == "ir.national_card"


def test_every_kind_with_rules_is_found_by_its_own_words():
    """A made-up page for every kind, built from the first rule of the kind: it is recognised as that kind."""
    found, total = 0, 0
    for pack in kinds.packs().values():
        for k in pack["kinds"]:
            rules = (k.get("detect") or {}).get("rules") or []
            if not rules:
                continue
            total += 1
            rule = rules[0]
            page = "\n".join((rule.get("top_any") or [])[:1] + (rule.get("all") or []) + (rule.get("any") or [])[:1])
            hit = kinds.recognise(page)
            found += bool(hit and hit["kind"] == k["id"])
    assert total >= 24 and found >= total * 0.9, (found, total)


# --- a protected app with two accounts ---------------------------------------------------------------------------------

@pytest.fixture()
def bank(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "tmp"))
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-" + uuid.uuid4().hex)
    monkeypatch.setattr(connections_service, "CONFIG_PATH", str(tmp_path / "connections.json"))
    os.makedirs(settings.UPLOAD_DIR)
    protection.set_directory(str(tmp_path / "protection"))
    protection.clear_key()
    protection.set_key(crypto.new_key())
    protection.mark_enabled(True)
    store.close_sessions()
    made = []

    def account():
        name = f"bank_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        try:
            u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
            db.add(u)
            db.commit()
            made.append(u.id)
            headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
            phone = {"Authorization": "Bearer " + create_access_token(
                {"sub": name, "kind": PHONE_KIND, "pw": password_tag(u)})}
            return type("Account", (), {"id": u.id, "name": name, "headers": headers, "phone": phone})
        finally:
            db.close()

    yield type("Bank", (), {"account": staticmethod(account), "tmp": tmp_path})
    ids = ",".join(map(str, made)) or "0"
    with engine.begin() as c:
        ws = ",".join(str(r[0]) for r in c.execute(text(f"SELECT id FROM workspaces WHERE user_id IN ({ids})"))) or "0"
        for sql in (f"DELETE FROM docbank_files WHERE user_id IN ({ids})",
                    f"DELETE FROM docbank_documents WHERE user_id IN ({ids})",
                    f"DELETE FROM docbank_settings WHERE user_id IN ({ids})",
                    f"DELETE FROM documents WHERE workspace_id IN ({ws})",
                    f"DELETE FROM workspaces WHERE id IN ({ws})",
                    f"DELETE FROM users WHERE id IN ({ids})"):
            c.execute(text(sql))
    store.close_sessions()
    protection.set_directory(None)
    protection.clear_key()
    protection._state_cache = None


def _open(account, ticket=None):
    r = client.post(f"{API}/open", json={"ticket": ticket}, headers=account.headers)
    assert r.status_code == 200, r.text
    return {**account.headers, "X-Docbank-Session": r.json()["session"]}


def _add(headers, kind="de.passport", title=TITLE, fields=None, data=PDF, name=FILE_NAME):
    meta = {"kind": kind, "title": title, "fields": fields if fields is not None else {"number": NUMBER, "expires": "2031-03-14"}}
    return client.post(f"{API}/documents", data={"meta": json.dumps(meta)}, files=[("files", (name, data, "application/pdf"))],
                       headers=headers)


def _files_under(folder):
    return [p for p in Path(folder).rglob("*") if p.is_file()]


# --- encrypted at rest -------------------------------------------------------------------------------------------------

def test_nothing_readable_is_written(bank):
    a = bank.account()
    h = _open(a)
    r = _add(h)
    assert r.status_code == 200, r.text
    doc = r.json()
    assert doc["title"] == TITLE and doc["fields"] == {"number": NUMBER, "expires": "2031-03-14"}
    assert doc["files"][0]["name"] == FILE_NAME and doc["files"][0]["size"] == len(PDF)
    fid = doc["files"][0]["id"]
    # reading it back, showing the file and an export all work
    assert client.get(f"{API}/documents", headers=h).json()["documents"][0]["title"] == TITLE
    assert client.get(f"{API}/documents/{doc['id']}/files/{fid}", headers=h).content == PDF
    assert client.post(f"{API}/documents/{doc['id']}/files/{fid}/export", json={"acknowledged": True}, headers=h).content == PDF

    with engine.connect() as c:
        sealed = c.execute(text("SELECT sealed FROM docbank_documents WHERE id = :i"), {"i": doc["id"]}).scalar()
        file_sealed, blob = c.execute(text("SELECT sealed, data FROM docbank_files WHERE id = :i"), {"i": fid}).one()
    marks = [TITLE.encode(), NUMBER.encode(), FILE_MARK, FILE_NAME.encode(), b"de.passport", b"2031-03-14"]
    for value in (sealed.encode(), file_sealed.encode(), bytes(blob)):
        assert not any(m in value for m in marks)
    assert crypto.is_token(sealed) and crypto.is_token(file_sealed) and bytes(blob).startswith(crypto.FILE_MAGIC)

    # the bank has a key of its own: the key of the other protected columns and files does not open it
    bank_key, fields_key, files_key = (protection.sub_key(p) for p in ("docbank", "fields", "files"))
    assert crypto.token_key_id(sealed) == crypto.key_id(bank_key) != crypto.key_id(fields_key)
    context = f"docbank_documents.sealed:{a.id}"
    assert json.loads(crypto.decrypt_text(bank_key, sealed, context))["title"] == TITLE
    with pytest.raises(crypto.WrongKey):
        crypto.decrypt_text(fields_key, sealed, context)
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt_text(bank_key, sealed, "docbank_documents.sealed:0")           # bound to its account
    assert bytes(blob)[len(crypto.FILE_MAGIC):len(crypto.FILE_MAGIC) + 4].hex() == crypto.key_id(bank_key) != crypto.key_id(files_key)

    # nothing readable anywhere on disk: the database file, the temporary folder, the uploads, the protection folder
    database = Path(engine.url.database)
    on_disk = [p for p in database.parent.glob(database.name + "*")] + _files_under(bank.tmp)
    assert database in on_disk
    for path in on_disk:
        raw = path.read_bytes()
        assert not any(m in raw for m in marks[:4]), path
    assert _files_under(settings.TEMP_DIR) == [] and _files_under(settings.UPLOAD_DIR) == []


def test_a_changed_file_is_noticed(bank):
    a = bank.account()
    h = _open(a)
    doc = _add(h).json()
    fid = doc["files"][0]["id"]
    with engine.begin() as c:
        blob = bytearray(c.execute(text("SELECT data FROM docbank_files WHERE id = :i"), {"i": fid}).scalar())
        blob[-5] ^= 1
        c.execute(text("UPDATE docbank_files SET data = :d WHERE id = :i"), {"d": bytes(blob), "i": fid})
    db = SessionLocal()
    try:
        with pytest.raises(crypto.CryptoError):
            store.read_file(db, a.id, doc["id"], fid)
    finally:
        db.close()


def test_only_with_protection_and_only_while_the_app_is_unlocked(bank):
    a = bank.account()
    h = _open(a)
    doc = _add(h).json()
    key = protection.key
    protection.clear_key()                                    # the app is locked: every open bank closes with it
    assert client.get(f"{API}/documents", headers=h).status_code == 423
    assert client.post(f"{API}/open", json={}, headers=a.headers).json()["code"] == "protection_locked"
    status = client.get(f"{API}/status", headers=a.headers).json()
    assert status["available"] is False and status["reminders"] == [] and status["count"] == 1
    protection.set_key(key)
    assert client.get(f"{API}/documents", headers=h).status_code == 423        # the old bank session is gone
    assert client.get(f"{API}/documents/{doc['id']}", headers=_open(a)).status_code == 200

    protection.mark_enabled(False)                            # protection off: the bank stores nothing
    try:
        r = client.post(f"{API}/open", json={}, headers=a.headers)
        assert r.status_code == 409 and r.json()["detail"]["code"] == "protection_off"
        assert client.get(f"{API}/status", headers=a.headers).json()["available"] is False
        db = SessionLocal()
        try:
            with pytest.raises(store.BankUnavailable):
                store.add_document(db, a.id, {"kind": "common.other", "fields": {}}, [("a.pdf", PDF)])
        finally:
            db.close()
    finally:
        protection.mark_enabled(True)


def test_protection_is_not_turned_off_while_the_bank_holds_documents(bank):
    a = bank.account()
    db = SessionLocal()
    try:
        ok = {"ok": True, "problems": []}
        assert protection_api._with_bank(ok, "disable", db) == ok
        doc = _add(_open(a)).json()
        blocked = protection_api._with_bank(ok, "disable", db)
        assert blocked["ok"] is False and blocked["problems"] == [protection_api.BANK_IN_USE]
        assert protection_api._with_bank(ok, "enable", db) == ok
        store.delete_document(db, a.id, doc["id"])
        assert protection_api._with_bank(ok, "disable", db) == ok
    finally:
        db.close()


# --- the lock ----------------------------------------------------------------------------------------------------------

def test_everything_needs_an_open_bank(bank):
    a = bank.account()
    doc = _add(_open(a)).json()
    fid = doc["files"][0]["id"]
    client.post(f"{API}/lock", headers=a.headers)
    calls = [("get", f"{API}/documents", {}), ("get", f"{API}/documents/{doc['id']}", {}),
             ("get", f"{API}/documents/{doc['id']}/files/{fid}", {}),
             ("post", f"{API}/documents/{doc['id']}/files/{fid}/export", {"json": {"acknowledged": True}}),
             ("put", f"{API}/documents/{doc['id']}", {"json": {"meta": {"kind": "common.other", "fields": {}}}}),
             ("delete", f"{API}/documents/{doc['id']}", {}),
             ("post", f"{API}/documents", {"data": {"meta": "{}"}, "files": [("files", ("a.pdf", PDF, "application/pdf"))]}),
             ("post", f"{API}/recognise", {"files": [("file", ("a.pdf", PDF, "application/pdf"))]}),
             ("post", f"{API}/documents/from-workspace", {"json": {"workspace_id": 1, "document_id": 1, "meta": {}}})]
    for headers in (a.headers, {**a.headers, "X-Docbank-Session": "made-up"}):
        for method, url, kw in calls:
            r = getattr(client, method)(url, headers=headers, **kw)
            assert r.status_code == 423 and r.json()["detail"]["code"] == "docbank_locked", (method, url)
    assert client.get(f"{API}/status", headers=a.headers).json()["open"] is False
    for method, url, kw in calls:                                   # and without signing in: nothing at all
        assert getattr(client, method)(url, **kw).status_code == 401


def test_a_session_ends_after_five_idle_minutes_and_belongs_to_one_account(bank, monkeypatch):
    a, b = bank.account(), bank.account()
    h = _open(a)
    assert store.IDLE_SECONDS == 300
    clock = [time.monotonic()]
    monkeypatch.setattr(store.time, "monotonic", lambda: clock[0])
    clock[0] += 299
    assert client.get(f"{API}/documents", headers=h).status_code == 200          # using it keeps it open
    clock[0] += 299
    assert client.get(f"{API}/status", headers=h).json()["open"] is True          # looking at the state does not
    clock[0] += 2
    assert client.get(f"{API}/documents", headers=h).status_code == 423
    h = _open(a)
    session = h["X-Docbank-Session"]
    assert client.get(f"{API}/documents", headers={**b.headers, "X-Docbank-Session": session}).status_code == 423
    again = _open(a)                                                               # opening again ends the older session
    assert client.get(f"{API}/documents", headers=h).status_code == 423
    assert client.get(f"{API}/documents", headers=again).status_code == 200
    assert client.post(f"{API}/lock", headers=a.headers).json() == {"open": False}
    assert client.get(f"{API}/documents", headers=again).status_code == 423


def test_confirmation_by_this_pc(bank, monkeypatch):
    a = bank.account()
    assert client.get(f"{API}/status", headers=a.headers).json()["lock_mode"] is None
    assert client.put(f"{API}/settings", json={"lock_mode": "nonsense"}, headers=a.headers).status_code == 400
    assert client.put(f"{API}/settings", json={"lock_mode": "device"}, headers=a.headers).json()["lock_mode"] == "device"

    def opened(ticket):
        return client.post(f"{API}/open", json={"ticket": ticket}, headers=a.headers)

    secret = settings.SECRET_KEY
    r = opened(None)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "confirmation_needed"
    assert opened("1.2.device.00").status_code == 403
    assert opened(store.make_ticket("another-secret", "device")).status_code == 403            # not made by this app
    assert opened(store.make_ticket(secret, "device", now=time.time() - 61)).status_code == 403    # too old
    forged = store.make_ticket(secret, "none").replace(".none.", ".device.")
    assert opened(forged).status_code == 403
    ticket = store.make_ticket(secret, "device")
    assert opened(ticket).status_code == 200
    assert opened(ticket).status_code == 403                                                   # a ticket opens once
    # a ticket that says "this PC has no confirmation" does not open a bank whose lock is the confirmation
    r = opened(store.make_ticket(secret, "none"))
    assert r.status_code == 403 and r.json()["detail"]["code"] == "confirmation_needed"
    # the token of the desktop side: the same value is asserted in desktop/test/docbank-lock.test.js
    assert store.ticket_key("s") == "c81cd955519e983972ab43ee255a6f4bfa272ea3946bfc957680a852caed0916"
    assert store.make_ticket("s", "device", now=1700000000, nonce="abc") == \
        "1700000000.abc.device.ab8a2fb79f5fa587ae5281a3adddc79193508c88e81e600ba7d89d1b4ed2e52e"

    # the lock is made weaker only from inside the open bank
    client.post(f"{API}/lock", headers=a.headers)
    r = client.put(f"{API}/settings", json={"lock_mode": "app"}, headers=a.headers)
    assert r.status_code == 423 and client.get(f"{API}/status", headers=a.headers).json()["lock_mode"] == "device"
    h = {**a.headers, "X-Docbank-Session": opened(store.make_ticket(secret, "device")).json()["session"]}
    assert client.put(f"{API}/settings", json={"lock_mode": "app"}, headers=h).json()["lock_mode"] == "app"
    client.post(f"{API}/lock", headers=a.headers)
    assert opened(None).status_code == 200                                                     # "app": no ticket needed

    # with the secret every copy of the app shares before the desktop app made its own, a ticket proves nothing
    monkeypatch.setattr(settings, "SECRET_KEY", store._FALLBACK_SECRET_PREFIX + "_x")
    assert store.ticket_method(store.make_ticket(settings.SECRET_KEY, "device")) is None


# --- out only on purpose -----------------------------------------------------------------------------------------------

def test_export_only_after_the_users_yes(bank):
    a = bank.account()
    h = _open(a)
    doc = _add(h).json()
    url = f"{API}/documents/{doc['id']}/files/{doc['files'][0]['id']}"
    for body in ({}, {"acknowledged": False}):
        r = client.post(url + "/export", json=body, headers=h)
        assert r.status_code == 400 and r.json()["detail"]["code"] == "not_acknowledged"
    assert client.get(url + "/export", headers=h).status_code == 405             # never by opening an address
    r = client.post(url + "/export", json={"acknowledged": True}, headers=h)
    assert r.content == PDF and r.headers["content-disposition"].startswith("attachment") and FILE_NAME in r.headers["content-disposition"]
    shown = client.get(url, headers=h)                                           # showing is not a download
    assert shown.headers["content-disposition"] == "inline" and shown.headers["cache-control"] == "no-store"
    # one file at a time: there is no route that gives several documents or files at once
    routes = [p for p in app.openapi()["paths"] if "docbank" in p]
    assert len(routes) >= 10
    assert sorted(p for p in routes if "export" in p) == [f"{API}/documents/{{document_id}}/files/{{file_id}}/export"]
    assert _files_under(settings.TEMP_DIR) == []


def test_what_is_stored_is_checked(bank):
    a = bank.account()
    h = _open(a)

    def code(r):
        assert r.status_code == 400, r.text
        return r.json()["detail"]["code"], r.json()["detail"].get("field")

    assert code(_add(h, kind="de.nothing")) == ("unknown_kind", "")
    assert code(_add(h, kind="de.tax_id", fields={"number": "123"})) == ("bad_field", "number")
    assert code(_add(h, fields={"expires": "31.02.2031"})) == ("bad_field", "expires")
    assert code(_add(h, name="program.exe")) == ("file_type", "")
    assert code(_add(h, data=b"")) == ("empty_file", "")
    assert client.get(f"{API}/documents", headers=h).json()["documents"] == []   # nothing half stored
    doc = _add(h, fields={"number": NUMBER, "expires": "14.03.2031"}).json()
    assert doc["expires"] == "2031-03-14" and doc["state"] == "valid" and doc["kind"] == "de.passport"
    changed = client.put(f"{API}/documents/{doc['id']}", headers=h, json={"meta": {
        "kind": "de.id_card", "title": "Ausweis", "fields": {"number": "L01X00T47", "expires": "sh:1410-01-20"}}}).json()
    assert changed["kind"] == "de.id_card" and changed["expires"] == "2031-04-09" and changed["files"] == doc["files"]
    assert client.delete(f"{API}/documents/{doc['id']}", headers=h).json() == {"deleted": True}
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM docbank_files WHERE document_id = :i"), {"i": doc["id"]}).scalar() == 0
    assert client.get(f"{API}/documents/{doc['id']}", headers=h).status_code == 404


# --- nothing else reaches it -------------------------------------------------------------------------------------------

class _Untouchable:
    """Stands in for the search index while the bank works: any use fails the test."""

    def __getattr__(self, name):
        raise AssertionError(f"the document bank touched the search index ({name})")


def test_the_bank_never_touches_the_search_index_and_no_other_account_sees_it(bank, monkeypatch):
    a, b = bank.account(), bank.account()
    with monkeypatch.context() as m:
        m.setattr(rag_service, "chroma_client", _Untouchable())
        m.setattr(rag_service, "get_or_create_collection", lambda *x, **k: _Untouchable().collection)
        h = _open(a)
        doc = _add(h).json()
        fid = doc["files"][0]["id"]
        assert client.get(f"{API}/documents", headers=h).status_code == 200
        assert client.get(f"{API}/documents/{doc['id']}/files/{fid}", headers=h).status_code == 200
        assert client.put(f"{API}/documents/{doc['id']}", headers=h,
                          json={"meta": {"kind": "de.passport", "title": TITLE, "fields": {}}}).status_code == 200
        assert client.get(f"{API}/status", headers=h).status_code == 200
    # the other account: an empty bank, and no way to the document by its number
    hb = {**b.headers, "X-Docbank-Session": client.post(f"{API}/open", json={}, headers=b.headers).json()["session"]}
    assert client.get(f"{API}/documents", headers=hb).json()["documents"] == []
    assert client.get(f"{API}/documents/{doc['id']}", headers=hb).status_code == 404
    assert client.get(f"{API}/documents/{doc['id']}/files/{fid}", headers=hb).status_code == 404
    assert client.post(f"{API}/documents/{doc['id']}/files/{fid}/export", json={"acknowledged": True}, headers=hb).status_code == 404
    assert client.delete(f"{API}/documents/{doc['id']}", headers=hb).status_code == 404
    assert client.get(f"{API}/status", headers=b.headers).json()["count"] == 0


def test_a_phone_never_opens_the_bank(bank):
    a = bank.account()
    doc = _add(_open(a)).json()
    assert client.get("/api/v1/auth/me", headers=a.phone).status_code == 200      # the phone's session itself is valid
    for method, url in (("get", "/status"), ("get", "/kinds"), ("post", "/open"), ("post", "/lock"), ("get", "/documents"),
                        ("put", "/settings"), ("post", "/suggest"), ("post", "/recognise"),
                        ("get", f"/documents/{doc['id']}"), ("delete", f"/documents/{doc['id']}")):
        r = getattr(client, method)(API + url, headers=a.phone)
        assert r.status_code == 403, (method, url, r.status_code)
    # and with a bank session taken from the PC it stays shut
    h = _open(a)
    assert client.get(f"{API}/documents", headers={**a.phone, "X-Docbank-Session": h["X-Docbank-Session"]}).status_code == 403


def test_search_other_programs_and_tool_servers_do_not_see_the_bank(bank):
    a = bank.account()
    db = SessionLocal()
    try:
        ws = models.Workspace(name="My documents", user_id=a.id)
        db.add(ws)
        db.commit()
    finally:
        db.close()
    soon = (date.today() + timedelta(days=12)).isoformat()
    _add(_open(a), fields={"number": NUMBER, "expires": soon})
    marks = (TITLE, NUMBER, FILE_NAME, "de.passport")

    def clean(response):
        assert response.status_code == 200, response.text
        assert not any(m in response.text for m in marks), response.text[:300]

    # the app's own search, the list of documents, the deadlines and the dashboard
    for word in (TITLE, NUMBER, FILE_NAME.split(".")[0]):
        r = client.get("/api/v1/search/global", params={"q": word}, headers=a.headers)
        clean(r)
        assert all(not v for v in r.json().values())
    clean(client.get("/api/v1/dashboard/deadlines", headers=a.headers))
    clean(client.get("/api/v1/dashboard/inbox", headers=a.headers))
    # other programs: the OpenAI-compatible interface and the tool server, with a valid key
    client.put("/api/v1/connections", json={"enabled": True}, headers=a.headers)
    key = client.post("/api/v1/connections/keys", json={"name": "test"}, headers=a.headers).json()["key"]
    other = {"Authorization": f"Bearer {key}"}
    clean(client.get("/v1/models", headers=other))

    def rpc(method, params=None):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, headers=other)

    tools = rpc("tools/list")
    clean(tools)
    assert {t["name"] for t in tools.json()["result"]["tools"]} == {"search_documents", "ask_documents", "upcoming_dates", "list_documents"}
    clean(rpc("tools/call", {"name": "list_documents", "arguments": {}}))
    clean(rpc("tools/call", {"name": "upcoming_dates", "arguments": {"days": 60}}))
    # a key of another program is no session of the app: the bank's own routes refuse it
    for path in ("/status", "/documents", "/kinds"):
        assert client.get(API + path, headers=other).status_code == 401
    # and no route of the bank exists outside the app's own interface
    paths = list(app.openapi()["paths"])
    assert len([p for p in paths if p.startswith(API + "/")]) >= 10 and any(p.startswith("/v1/") for p in paths)
    assert [p for p in paths if "docbank" in p and not p.startswith(API + "/")] == []
    assert not [p for p in paths if p.startswith(("/v1", "/mcp")) and "bank" in p]


# the parts of the app through which text leaves a chat or the PC: none of them may know the bank
MUST_NOT_KNOW = [
    "backend/app/services/document_access.py", "backend/app/api/mcp_server.py", "backend/app/api/mcp.py",
    "backend/app/api/openai_compat.py", "backend/app/services/rag_service.py", "backend/app/services/kb_service.py",
    "backend/app/services/memory_service.py", "backend/app/services/llm_service.py", "backend/app/services/mcp_service.py",
    "backend/app/services/connections_service.py", "backend/app/services/summaries.py", "backend/app/services/secure_index.py",
    "backend/app/services/household.py", "backend/app/services/image_question.py", "backend/app/services/deadlines_service.py",
    "backend/app/api/chat.py", "backend/app/api/search.py", "backend/app/api/dashboard.py", "backend/app/api/documents.py",
    "backend/app/api/household.py", "backend/app/api/studio.py", "backend/app/api/connections.py",
    "desktop/webtask-core.js", "desktop/webtask.js", "desktop/webtask-page.js", "desktop/tool-policy.js", "desktop/mcp.js",
    "desktop/mcp-client.js", "desktop/mcpb.js", "desktop/phonelink.js", "desktop/phone-direct.js", "desktop/phone-relay.js",
    "desktop/terminal-core.js", "desktop/browser-core.js", "desktop/connections.js", "desktop/connections-core.js",
]
MAY_KNOW = {"api/docbank.py", "api/__init__.py", "api/protection.py", "services/docbank_store.py", "services/docbank_kinds.py",
            "db/models.py"}


def test_the_ways_out_do_not_know_the_bank():
    for rel in MUST_NOT_KNOW:
        path = ROOT / rel
        if not path.exists():
            assert rel.startswith("desktop/"), f"{rel} is gone: name the file that replaced it"
            continue                                                        # the engine alone is checked out (Docker)
        assert not re.search(r"docbank", path.read_text(encoding="utf-8"), re.IGNORECASE), f"{rel} must not know the document bank"
    # in the engine, only the bank's own files (and the two that register it) name it at all
    knowing = {str(p.relative_to(ROOT / "backend" / "app")).replace(os.sep, "/")
               for p in (ROOT / "backend" / "app").rglob("*.py") if re.search(r"docbank", p.read_text(encoding="utf-8"), re.IGNORECASE)}
    assert knowing == MAY_KNOW, knowing ^ MAY_KNOW
    phone = ROOT / "mobile"
    if phone.exists():                                                      # the phone wallet is a later step
        for p in phone.rglob("*"):
            if p.is_file() and p.suffix in (".kt", ".swift", ".js", ".ts", ".tsx", ".dart"):
                assert "docbank" not in p.read_text(encoding="utf-8", errors="ignore").lower(), p


# --- "keep this in the document bank?" ---------------------------------------------------------------------------------

def _workspace_document(account, tmp, body: bytes = PDF, name="Abrechnung Oktober.pdf"):
    db = SessionLocal()
    try:
        ws = models.Workspace(name="Papers", user_id=account.id)
        db.add(ws)
        db.commit()
        path = str(Path(settings.UPLOAD_DIR) / (uuid.uuid4().hex + ".pdf"))
        vault.write_bytes(path, body)
        doc = models.Document(workspace_id=ws.id, filename=name, filepath=path, file_type="pdf", status="indexed")
        db.add(doc)
        db.commit()
        return {"workspace_id": ws.id, "document_id": doc.id}
    finally:
        db.close()


def test_the_question_after_an_upload(bank, monkeypatch):
    a, b = bank.account(), bank.account()
    ref = _workspace_document(a, bank.tmp)
    page = {"text": PAYSLIP}
    monkeypatch.setattr("app.api.documents._indexed_pages", lambda ws, user, path: {1: page["text"]})
    hit = client.post(f"{API}/suggest", json=ref, headers=a.headers).json()
    assert hit["kind"] == "de.payslip" and hit["fields"]["period"] == "10/2026" and hit["name"] == "Payslip"
    assert client.post(f"{API}/suggest?lang=fa", json=ref, headers=a.headers).json()["name"] == "فیش حقوق"
    assert client.post(f"{API}/suggest", json=ref, headers=b.headers).status_code == 404     # not the other account's letter
    # not sure: no question
    page["text"] = ONLY_MENTIONS
    assert client.post(f"{API}/suggest", json=ref, headers=a.headers).json() == {"kind": None}
    # "do not ask again for this kind", and asking again from the settings
    page["text"] = PAYSLIP
    muted = client.put(f"{API}/settings", json={"mute_kind": "de.payslip"}, headers=a.headers).json()
    assert muted["muted_kinds"] == ["de.payslip"]
    assert client.post(f"{API}/suggest", json=ref, headers=a.headers).json() == {"kind": None}
    assert client.put(f"{API}/settings", json={"unmute_kind": "de.payslip"}, headers=a.headers).json()["muted_kinds"] == []
    assert client.post(f"{API}/suggest", json=ref, headers=a.headers).json()["kind"] == "de.payslip"
    # a country that is switched off is not asked about
    assert client.put(f"{API}/settings", json={"packs": ["ir"]}, headers=a.headers).json()["packs"] == ["ir"]
    assert client.post(f"{API}/suggest", json=ref, headers=a.headers).json() == {"kind": None}
    client.put(f"{API}/settings", json={"packs": ["de", "ir"]}, headers=a.headers)
    # the question stores nothing; only the user's yes does, and it needs the open bank
    assert client.get(f"{API}/status", headers=a.headers).json()["count"] == 0
    body = {**ref, "meta": {"kind": "de.payslip", "title": "Oktober", "fields": hit["fields"]}}
    assert client.post(f"{API}/documents/from-workspace", json=body, headers=a.headers).status_code == 423
    h = _open(a)
    kept = client.post(f"{API}/documents/from-workspace", json=body, headers=h)
    assert kept.status_code == 200 and kept.json()["files"][0]["name"] == "Abrechnung Oktober.pdf"
    fid = kept.json()["files"][0]["id"]
    assert client.get(f"{API}/documents/{kept.json()['id']}/files/{fid}", headers=h).content == PDF
    db = SessionLocal()
    try:                                                         # the letter in the workspace stays as it is
        assert db.query(models.Document).filter(models.Document.id == ref["document_id"]).count() == 1
    finally:
        db.close()
    hb = {**b.headers, "X-Docbank-Session": client.post(f"{API}/open", json={}, headers=b.headers).json()["session"]}
    assert client.post(f"{API}/documents/from-workspace", json=body, headers=hb).status_code == 404
    # with protection off there is no question at all
    protection.mark_enabled(False)
    try:
        assert client.post(f"{API}/suggest", json=ref, headers=a.headers).json() == {"kind": None}
    finally:
        protection.mark_enabled(True)


def test_recognising_a_chosen_file_stores_nothing(bank, monkeypatch):
    a = bank.account()
    h = _open(a)
    client.put(f"{API}/settings", json={"mute_kind": "de.passport"}, headers=a.headers)
    with monkeypatch.context() as m:
        m.setattr(bank_api, "_text_of", lambda name, data: PASSPORT)
        r = client.post(f"{API}/recognise", files=[("file", ("pass.jpg", b"\xff\xd8photo", "image/jpeg"))], headers=h)
        # the user chose the file for the bank himself: the kind is named even if he does not want to be asked after uploads
        assert r.json()["kind"] == "de.passport" and r.json()["fields"]["expires"] == "2031-03-14"
        assert client.post(f"{API}/recognise", files=[("file", ("x.exe", b"MZ", "application/octet-stream"))], headers=h).status_code == 400
        assert client.get(f"{API}/status", headers=a.headers).json()["count"] == 0
    # a real PDF is read through a scratch copy that is gone afterwards; a file that is no PDF gives no text and no error
    assert bank_api._text_of("broken.pdf", PDF) == "" and bank_api._text_of("photo.png", b"not a picture") == ""
    assert _files_under(settings.TEMP_DIR) == []


# --- reminders ---------------------------------------------------------------------------------------------------------

def test_reminders_name_the_kind_and_the_days_only(bank):
    a = bank.account()
    h = _open(a)
    day = lambda n: (date.today() + timedelta(days=n)).isoformat()
    _add(h, kind="de.passport", fields={"number": NUMBER, "expires": day(20)})
    _add(h, kind="de.id_card", title="Ausweis", fields={"expires": day(-3)})
    _add(h, kind="de.driving_licence", title="far away", fields={"expires": day(900)})
    _add(h, kind="de.tax_id", title="no end", fields={"number": "12345678901"})
    client.post(f"{API}/lock", headers=a.headers)
    status = client.get(f"{API}/status", headers=a.headers)                       # shown while the bank is locked
    assert status.json()["reminders"] == [
        {"kind": "de.id_card", "days_left": -3, "state": "expired", "step": 30},
        {"kind": "de.passport", "days_left": 20, "state": "soon", "step": 30}]
    assert not any(m in status.text for m in (TITLE, NUMBER, FILE_NAME, "Ausweis", "12345678901"))
    states = {d["kind"]: (d["state"], d["days_left"]) for d in client.get(f"{API}/documents", headers=_open(a)).json()["documents"]}
    assert states == {"de.passport": ("soon", 20), "de.id_card": ("expired", -3), "de.driving_licence": ("valid", 900),
                      "de.tax_id": (None, None)}
