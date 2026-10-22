import tkinter as tk
import os
from tkinter import filedialog
import ParseSched

def choose_file():
    file_path = filedialog.askopenfilename()
    if file_path:
        label_path.config(text=os.path.basename(file_path))

# Paleta kolorów
background_color = "#C097F6"
primary_color = "#4F248C"
secondary_color = "#AB85DE"

# Tworzenie głównego okna
window = tk.Tk()
window.title("Importer planu")
window.geometry("300x125")
window.config(bg=background_color)


# --- Pierwszy wiersz ---
label = tk.Label(window, text="Imię:")
label.grid(row=0, column=0, sticky="w", padx=20, pady=15)
label.config(bg=background_color, fg=primary_color)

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

import_Btn = tk.Button(window, text="Importuj plan", command=choose_file)
import_Btn.grid(row=2, column=0, columnspan=2, pady=5)
import_Btn.config(bg=secondary_color, fg=primary_color)

# Uruchomienie aplikacji
window.mainloop()