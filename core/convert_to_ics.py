from datetime import datetime

from icalendar import Calendar, Event
import pytz

def convert_to_ics(output, name, year, month, color):
    cal = Calendar()
    cal.add('prodid', '-//Schedule converter//mxm.dk//')
    cal.add('version', '2.0')

    tz = pytz.timezone('Europe/Warsaw')
    data = f"{year}-{month}"

    for c in output.cells[name.upper()]:
        ## ADD ERROR HANDLING HERE for cases where c.day or c.label is not valid
        if c.label == "wolne":
            continue
        elif c.label == "urlop":
            continue
        elif c.label.startswith("??"):
            continue ##Ask user what to do with this label for example, manually add day 
        else:
            begins = c.label.split("-")

        start_time = tz.localize(datetime.strptime(f"{data}-{c.day} {begins[0]}", "%Y-%m-%d %H"))
        end_time = tz.localize(datetime.strptime(f"{data}-{c.day} {begins[1]}", "%Y-%m-%d %H"))


        event = Event()
        event.add('summary', c.label)
        event.add('description', f"Zmiana: {c.label}")
        event.add('dtstart', start_time)
        event.add('dtend', end_time)
        event.add('color', color)
        cal.add_component(event)

    return cal




