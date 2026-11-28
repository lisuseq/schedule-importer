import tkinter as tk
import os
from tkinter import filedialog, ttk
from core.parse_schedule import parse_schedule
from core.convert_to_ics  import convert_to_ics
from core.send_to_google_calendar import send_to_google_calendar

## Temporary global variables

global debug_mode
debug_mode = True
global icsMode
icsMode = False
global googleMode
googleMode = True

## ---------------------------

def choose_file():
    global file_path
    file_path = filedialog.askopenfilename()

    if file_path:
        label_path.config(text=os.path.basename(file_path))

def main():
    # Implementation for main processing
    global file_path
    if not correct_date_format():
        tk.messagebox.showerror("Błąd", "Niepoprawny format daty. Użyj formatu rrrr-mm.")
        return

    output = parse_schedule(file_path, text_input.get())
    if debug_mode:
        show_table(output, text_input.get())

    if icsMode:
        calendar = convert_to_ics(output, text_input.get(), text_input_date.get()[:4], text_input_date.get()[5:7])
        file_path = filedialog.asksaveasfilename(defaultextension=".ics", filetypes=[("iCalendar files", "*.ics")])

        if file_path:
            with open(file_path, 'wb') as f:
                f.write(calendar.to_ical())

    if googleMode:
        send_to_google_calendar(output, text_input.get(), text_input_date.get()[:4], text_input_date.get()[5:7], color='11') 
        # Implement Google Calendar integration here
        pass

    pass

def show_table(output, name):
    okno = tk.Toplevel()
    okno.title(f"Debug - {name}")

    table = ttk.Treeview(
        okno,
        columns=("day", "label"),
        show="headings"
    )

    table.heading("day", text="Day")
    table.heading("label", text="Label")

    table.pack(fill="both", expand=True)

    for c in output.cells[name.upper()]:
        table.insert("", "end", values=(c.day, c.label))

def correct_date_format():
    date_str = text_input_date.get()
    if len(date_str) != 7 or date_str[4] != '-':
        return False
    year, month = date_str.split('-')
    if not (year.isdigit() and month.isdigit()):
        return False
    if not (1 <= int(month) <= 12):
        return False
    return True

# Paleta kolorów
background_color = "#C097F6"
primary_color = "#4F248C"
secondary_color = "#AB85DE"

# Tworzenie głównego okna
window = tk.Tk()
window.title("Importer planu")
window.geometry("400x200")
window.config(bg=background_color)


# --- Pierwszy wiersz ---
label_name = tk.Label(window, text="Imię:")
label_name.grid(row=0, column=0, sticky="w", padx=20, pady=15)
label_name.config(bg=background_color, fg=primary_color)

text_input = tk.Entry(window, width=25)
text_input.grid(row=0, column=1, sticky="w", padx=0, pady=15)
text_input.config(bg=secondary_color, fg=primary_color)

# --- Drugi wiersz ---
choose_File_Btn = tk.Button(window, text="Wybierz plik", command=choose_file)
choose_File_Btn.grid(row=1, column=0, sticky="w", padx=20, pady=5)
choose_File_Btn.config(bg=secondary_color, fg=primary_color)

label_path = tk.Label(window, text="Nazwa:")
label_path.grid(row=1, column=1, sticky="w", padx=0, pady=5)
label_path.config(bg=background_color, fg=primary_color)

# --- Trzeci wiersz ---

label_date = tk.Label(window, text="Wybierz miesiąc i rok (rrrr-mm):")
label_date.grid(row=2, column=0, sticky="w", padx=20, pady=5)
label_date.config(bg=background_color, fg=primary_color)

text_input_date = tk.Entry(window, width=25)
text_input_date.grid(row=2, column=1, sticky="w", padx=0, pady=5)
text_input_date.config(bg=secondary_color, fg=primary_color)

# --- Czwarty wiersz ---
"""
label_date = tk.Label(window, text="Wybierz miesiąc i rok (rrrr-mm):")
label_date.grid(row=3, column=0, sticky="w", padx=20, pady=5)
label_date.config(bg=background_color, fg=primary_color)

text_input_date = tk.Entry(window, width=25)
text_input_date.grid(row=3, column=1, sticky="w", padx=0, pady=5)
text_input_date.config(bg=secondary_color, fg=primary_color)
"""

# --- Piąty wiersz ---

import_Btn = tk.Button(window, text="Importuj plan", command=main)
import_Btn.grid(row=4, column=0, columnspan=2, pady=5)
import_Btn.config(bg=secondary_color, fg=primary_color)

# Uruchomienie aplikacji
window.mainloop()