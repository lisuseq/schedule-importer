import hashlib
from datetime import datetime, timedelta
from unicodedata import name
from googleapiclient.errors import HttpError

TZ = "Europe/Warsaw"

def send_to_google_calendar(output, name, year, month):
    """
    Słownik do dalszej pracy: {osoba: {dzień: {typ, start, koniec, etykieta, blad}}}.
    typ: 'shift' (zmiana), 'off' (wolne), 'leave' (urlop), 'empty' (puste), 'uncertain'.
    """
    service = get_service()
    for c in output.cells[name.upper()]:
        ## ADD ERROR HANDLING FOR GOOGLE CALENDAR API CALLS
        added, skipped = 0, 0
        if c.label == "wolne" or c.label == "urlop":
            continue  # Skip free days
        hours= c.label.split("-")
        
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
            'id': make_event_id(c.__dict__),  # Create a unique ID for the event
        }
        add_events_to_google_calendar(service, [event])  # Assuming `service` is defined and authenticated elsewhere


def add_events_to_google_calendar(service, event):
    added, skipped = 0, 0 
    try:
        # Assuming `service` is an authenticated Google Calendar API service instance
        service.events().insert(calendarId='primary', body=event).execute()
        added += 1
    except HttpError as error:
        print(f"An error occurred: {error}")
        skipped += 1
    print(f"Events added: {added}, Events skipped: {skipped}")
    pass

def make_event_id(event):
    # Create a unique event ID based on the event's details
    event_str = f"{event['summary']}{event['start']['dateTime']}{event['end']['dateTime']}"
    return hashlib.md5(event_str.encode()).hexdigest()

