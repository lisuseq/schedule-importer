import hashlib
import os
import json
import keyring
import platform

from datetime import datetime, timedelta
from unicodedata import name
from googleapiclient.errors import HttpError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from pathlib import Path


SCOPES = ["https://www.googleapis.com/auth/calendar"]
TZ = "Europe/Warsaw"
CALENDAR_ID = "primary"
BASE_DIR = Path(__file__).resolve().parent.parent
CONF_DIR = BASE_DIR / "conf"

TOKEN_SERVICE = "Schedule-Importer.GoogleCalendar"
TOKEN_USERNAME = "default"

def send_to_google_calendar(output, name, year, month, color='11'):
    """
    Słownik roboczy: {osoba: {dzień: {typ, start, koniec, etykieta, blad}}}.
    typ: 'shift' (zmiana), 'off' (wolne), 'leave' (urlop), 'empty' (puste), 'uncertain'.
    """
    service = get_service_windows() if platform.system() == "Windows" else get_service_universal()
    events = build_events(output, name, year, month, color)
    add_events_to_google_calendar(service, events)

def build_events(output, name, year, month, color):
    events = []
    for c in output.cells[name.upper()]:
        if c.label == "wolne" or c.label == "urlop":
            continue
        hours = c.label.split("-")
        event = {
            'summary': c.label,
            'start': {
                'dateTime': datetime(year=int(year), month=int(month), day=c.day, hour=int(hours[0]), minute=0).isoformat(),
                'timeZone': TZ,
            },
            'end': {
                'dateTime': datetime(year=int(year), month=int(month), day=c.day, hour=int(hours[1]), minute=0).isoformat(),
                'timeZone': TZ,
            },
            'colorId': color,
        }
        event["id"] = make_event_id(event)
        events.append(event)
    return events

def add_events_to_google_calendar(service, events):
    added, skipped = 0, 0 
    for event in events:
        try:
            service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
            added += 1
        except HttpError as error:
            if error.resp.status == 409:  # Conflict error, event already exists
                print(f"Event already exists: {event['summary']} on {event['start']['dateTime']}")
                skipped += 1
            else:
                print(f"An error occurred: {error}")
    print(f"Events added: {added}, Events skipped: {skipped}")
    pass

def make_event_id(event):
    # Create a unique event ID based on the event's details
    event_str = f"{event['summary']}{event['start']['dateTime']}{event['end']['dateTime']}"
    return hashlib.md5(event_str.encode()).hexdigest()

def get_service_universal():
    creds = None
    if os.path.exists(CONF_DIR / "token.json"):
        creds = Credentials.from_authorized_user_file(CONF_DIR / "token.json", SCOPES)
 
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CONF_DIR / "credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)  # otworzy przeglądarkę
        with open(CONF_DIR / "token.json", "w") as f:
            f.write(creds.to_json())
 
    return build("calendar", "v3", credentials=creds)

def get_service_windows():
    # Pobranie tokenu z bezpiecznego magazynu Windows
    token_data = keyring.get_password(
        TOKEN_SERVICE,
        TOKEN_USERNAME
    )

    creds = None

    if token_data:
        creds = Credentials.from_authorized_user_info(
            json.loads(token_data),
            SCOPES
        )

    # Jeśli token nie istnieje lub wygasł
    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                CONF_DIR / "credentials.json",
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        # Zapis do Windows Credential Manager
        keyring.set_password(
            TOKEN_SERVICE,
            TOKEN_USERNAME,
            creds.to_json()
        )
 
    return build("calendar", "v3", credentials=creds)
