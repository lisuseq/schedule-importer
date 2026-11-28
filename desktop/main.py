import tkinter as tk
import os
import threading
import queue
import traceback
from tkinter import filedialog, ttk, messagebox
from core.parse_schedule import parse_schedule
from core.convert_to_ics  import convert_to_ics
from core.send_to_google_calendar import send_to_google_calendar
from desktop.config import load_colors

# Obsługa okna ładowania
result_queue = queue.Queue()
loading_win = None

# Paleta kolorów
background_color = "#C097F6"
primary_color = "#4F248C"
secondary_color = "#AB85DE"
white_color = "#FFFFFF"

# Główne okno
window = tk.Tk()
window.title("Importer planu")
window.geometry("480x680")
window.config(bg=background_color)
window.resizable(False, False)

selected_file = None

# Zmienna przechowująca wybór eksportu
export_choice = tk.StringVar(value="ics")

## Temporary global variables

global debug_mode
debug_mode = True

COLORS = load_colors()
SWATCH = 26    # średnica kółka
GAP = 8        # odstęp między kółkami
RING = 3       # grubość obwódki zaznaczenia


## ---------------------------

def choose_file():
    global file_path
    file_path = filedialog.askopenfilename()

    if file_path:
        label_path.config(text=os.path.basename(file_path))

color_choice = tk.StringVar()

def current_mode():
    return export_choice.get()          # "google" albo "ics"

def current_colors():
    return COLORS[current_mode()]["colors"]

def select_color(name):
    color_choice.set(name)
    draw_swatches()


def draw_swatches():
    color_canvas.delete("all")
    selected = color_choice.get()

    for i, (name, data) in enumerate(current_colors().items()):
        x = RING + i * (SWATCH + GAP)
        y = RING
        tag = f"sw{i}"
        is_selected = (name == selected)

        color_canvas.create_oval(
            x, y, x + SWATCH, y + SWATCH,
            fill=data["preview"],
            outline=primary_color if is_selected else white_color,
            width=RING if is_selected else 1,
            tags=tag,
        )
        color_canvas.tag_bind(tag, "<Button-1>", lambda e, n=name: select_color(n))
        color_canvas.tag_bind(tag, "<Enter>", lambda e, n=name: (
            color_canvas.config(cursor="hand2"),
            color_name_label.config(text=n),
        ))
        color_canvas.tag_bind(tag, "<Leave>", lambda e: (
            color_canvas.config(cursor=""),
            color_name_label.config(text=color_choice.get()),
        ))

    color_name_label.config(text=selected)

def refresh_colors(*_):
    color_choice.set(COLORS[current_mode()]["default"])
    draw_swatches()

def get_selected_color():
    return current_colors()[color_choice.get()]["value"]

# Asynchroniczne wykonywanie pracy w tle 
def worker(mode, path, name, year, month, color):
    try:
        output = parse_schedule(path, name)
        calendar = None
        if mode == "ics":
            calendar = convert_to_ics(output, name, year, month, color=color)
        elif mode == "google":
            send_to_google_calendar(output, name, year, month, color=color)
        result_queue.put(("ok", output, calendar))
    except Exception as e:
        result_queue.put(("error", e, traceback.format_exc()))

# Kolejka
def poll_queue(mode, name):
    try:
        status, a, b = result_queue.get_nowait()
    except queue.Empty:
        window.after(100, poll_queue, mode, name)   # sprawdź ponownie za chwilę
        return

    hide_loading()
    import_button.config(state="normal")

    if status == "error":
        print(b)   # pełny traceback w konsoli
        messagebox.showerror("Błąd", f"Import nie powiódł się:\n{a}")
        return

    output, calendar = a, b
    if debug_mode:
        show_table(output, name)

    if mode == "ics":
        save_path = filedialog.asksaveasfilename(
            defaultextension=".ics", filetypes=[("iCalendar files", "*.ics")]
        )
        if save_path:
            with open(save_path, "wb") as f:
                f.write(calendar.to_ical())
            messagebox.showinfo("Gotowe", "Plik ICS został zapisany.")
    else:
        messagebox.showinfo("Gotowe", "Wydarzenia zostały dodane do kalendarza Google.")

def main():
    if not file_path:
        messagebox.showerror("Błąd", "Wybierz plik z planem.")
        return
    if not correct_date_format():
        messagebox.showerror("Błąd", "Niepoprawny format daty. Użyj formatu rrrr-mm.")
        return

    name = text_input.get()
    year = text_input_date.get()[:4]
    month = text_input_date.get()[5:7]
    mode = export_choice.get()
    color = get_selected_color()

    import_button.config(state="disabled")
    if mode == "google":
        show_loading("Wysyłanie do Google Calendar...\n(przy pierwszym logowaniu dokończ autoryzację w przeglądarce)")
    else:
        show_loading("Przetwarzanie planu...")

    threading.Thread(
        target=worker,
        args=(mode, file_path, name, year, month, color),
        daemon=True,
    ).start()
    window.after(100, poll_queue, mode, name)

# Wyświetlanie debug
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

# Ekran ładowania
def show_loading(text):
    global loading_win
    loading_win = tk.Toplevel(window)
    loading_win.title("Importowanie")
    loading_win.config(bg=background_color)
    loading_win.resizable(False, False)
    loading_win.transient(window)
    loading_win.protocol("WM_DELETE_WINDOW", lambda: None)   # nie da się zamknąć krzyżykiem

    w, h = 320, 150
    x = window.winfo_x() + (window.winfo_width() - w) // 2
    y = window.winfo_y() + (window.winfo_height() - h) // 2
    loading_win.geometry(f"{w}x{h}+{x}+{y}")

    tk.Label(
        loading_win, text=text, bg=background_color, fg=primary_color,
        font=("Arial", 12, "bold"), wraplength=280, justify="center"
    ).pack(pady=(22, 12))

    bar = ttk.Progressbar(
        loading_win, mode="indeterminate", length=240,
        style="Purple.Horizontal.TProgressbar"
    )
    bar.pack()
    bar.start(12)

    loading_win.grab_set()   # blokuje klikanie w główne okno


def hide_loading():
    global loading_win
    if loading_win is not None:
        loading_win.grab_release()
        loading_win.destroy()
        loading_win = None

# ==============================
# MOTYW CLAM
# ==============================

style = ttk.Style()
style.theme_use("clam")
style.configure(
    "Purple.Horizontal.TProgressbar",
    troughcolor=secondary_color,
    background=primary_color,
    bordercolor=secondary_color,
    lightcolor=primary_color,
    darkcolor=primary_color,
)

# ==============================
# NAGŁÓWEK
# ==============================

tk.Label(
    window,
    text="Importer planu",
    font=("Arial", 23, "bold"),
    bg=background_color,
    fg=primary_color
).pack(pady=(20, 15))

# ==============================
# DANE
# ==============================

tk.Label(
    window,
    text="Dane:",
    font=("Arial", 14, "bold"),
    bg=background_color,
    fg=primary_color
).pack(anchor="w", padx=35, pady=(10, 8))

form = tk.Frame(
    window,
    bg=secondary_color,
    padx=15,
    pady=10
)
form.pack(fill="x", padx=30)
form.columnconfigure(1, weight=1)

label_font = ("Arial", 11)


# Imię
tk.Label(
    form,
    text="Imię:",
    bg=secondary_color,
    fg=primary_color,
    font=label_font
).grid(row=0, column=0, sticky="w", pady=8)

text_input = tk.Entry(
    form,
    bg=white_color,
    fg=primary_color,
    relief="flat",
    highlightthickness=0,
    font=label_font
)
text_input.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=8, ipady=3)


# Plik
choose_File_Btn = tk.Button(
    form,
    text="Wybierz plik",
    command=choose_file,
    bg=primary_color,
    fg=white_color,
    activebackground="#6939A8",
    activeforeground=white_color,
    relief="flat",
    font=("Arial", 10, "bold"),
    cursor="hand2",
    padx=10
)
choose_File_Btn.grid(row=1, column=0, sticky="w", pady=8)

label_path = tk.Label(
    form,
    text="Nie wybrano pliku",
    bg=secondary_color,
    fg=primary_color,
    font=label_font,
    anchor="w",
    justify="left",
    wraplength=200
)
label_path.grid(row=1, column=1, sticky="w", padx=(10, 0))


# Miesiąc i rok
tk.Label(
    form,
    text="Miesiąc (rrrr-mm):",
    bg=secondary_color,
    fg=primary_color,
    font=label_font
).grid(row=2, column=0, sticky="w", pady=8)

text_input_date = tk.Entry(
    form,
    bg=white_color,
    fg=primary_color,
    relief="flat",
    highlightthickness=0,
    font=label_font
)
text_input_date.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=8, ipady=3)


# ==============================
# WYBÓR EKSPORTU
# ==============================

tk.Label(
    window,
    text="Sposób eksportu:",
    font=("Arial", 14, "bold"),
    bg=background_color,
    fg=primary_color
).pack(anchor="w", padx=35, pady=(20, 8))


export_frame = tk.Frame(
    window,
    bg=secondary_color,
    padx=15,
    pady=10
)
export_frame.pack(fill="x", padx=30)


# Google Calendar
tk.Radiobutton(
    export_frame,
    text="📅  Google Calendar",
    variable=export_choice,
    value="google",
    font=("Arial", 12, "bold"),
    bg=secondary_color,
    fg=primary_color,
    selectcolor=background_color,
    activebackground=secondary_color,
    activeforeground=primary_color
).pack(anchor="w", pady=5)


# ICS
tk.Radiobutton(
    export_frame,
    text="📄  Generuj plik ICS",
    variable=export_choice,
    value="ics",
    font=("Arial", 12, "bold"),
    bg=secondary_color,
    fg=primary_color,
    selectcolor=background_color,
    activebackground=secondary_color,
    activeforeground=primary_color
).pack(anchor="w", pady=5)


# ==============================
# WYBÓR KOLORU
# ==============================

tk.Label(
    window,
    text="Kolor wydarzeń:",
    font=("Arial", 14, "bold"),
    bg=background_color,
    fg=primary_color
).pack(anchor="w", padx=35, pady=(15, 8))

color_box = tk.Frame(window, bg=secondary_color, padx=15, pady=12)
color_box.pack(fill="x", padx=30)

color_canvas = tk.Canvas(
    color_box,
    bg=secondary_color,
    highlightthickness=0,
    height=SWATCH + 2 * RING + 2,
)
color_canvas.pack(fill="x")

color_name_label = tk.Label(
    color_box,
    text="",
    bg=secondary_color,
    fg=primary_color,
    font=("Arial", 11, "bold"),
)
color_name_label.pack(anchor="w", pady=(8, 0))

export_choice.trace_add("write", refresh_colors)
refresh_colors()

# ==============================
# PRZYCISK IMPORTU
# ==============================

import_button = tk.Button(
    window,
    text="Importuj plan",
    command=main,
    bg=primary_color,
    fg=white_color,
    activebackground="#6939A8",
    activeforeground=white_color,
    relief="flat",
    font=("Arial", 12, "bold"),
    cursor="hand2",
    width=25,
    pady=8
)
import_button.pack(pady=22)


window.mainloop()
