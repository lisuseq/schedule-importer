from __future__ import annotations

import csv
import difflib
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import cv2
import numpy as np

# Słownik do poprawiania imion odczytanych przez OCR
IMIONA_ZNANE = []
ZMIANY = {"7":"15", "8": "16", "9": "17", "10": "18", "11": "19", "12": "20", "13": "21", "14": "22", "15": "23"} 
OPCJE = {s + e: (int(s), int(e)) for s, e in ZMIANY.items()}     # "917" -> (9, 17)

_OBROTY = {"cw": cv2.ROTATE_90_CLOCKWISE, "ccw": cv2.ROTATE_90_COUNTERCLOCKWISE,
           "180": cv2.ROTATE_180}

ProgressFn = Callable[[int, int, str], None]     # (zrobione, wszystkie, opis)


class ScheduleError(Exception):
    """Błąd czytelny dla użytkownika (zły plik, nie wykryto tabeli, nieznana osoba)."""


@dataclass
class Cell:
    day: int
    kind: str                       # 'shift' | 'off' | 'leave' | 'empty' | 'uncertain'
    label: str                      # np. '9-17', 'wolne', 'urlop', 'puste'
    start: Optional[int] = None     # godzina początku (tylko dla 'shift')
    end: Optional[int] = None
    raw: str = ''                   # surowy tekst z OCR
    guessed: bool = False           # True = zmiana dopasowana "na oko" (do sprawdzenia)

    @property
    def needs_check(self) -> bool:
        return self.guessed or self.kind == 'uncertain'


@dataclass
class Layout:
    image: np.ndarray               # obraz po ewentualnym obrocie (BGR)
    ys: List[int]
    xs: List[int]
    people: List[str]               # imiona odczytane z planu (od góry)
    days: int
    grid_debug: np.ndarray          # obraz z narysowaną siatką


@dataclass
class ScheduleResult:
    layout: Layout
    people: List[str]               # osoby faktycznie odczytane
    cells: Dict[str, List[Cell]]
    read_debug: np.ndarray          # powiększony obraz z odczytem w komórkach
    grid_debug_path: Optional[str] = None
    read_debug_path: Optional[str] = None

    @property
    def days(self) -> int:
        return self.layout.days

    @property
    def uncertain_count(self) -> int:
        return sum(c.needs_check for lst in self.cells.values() for c in lst)

    @property
    def ok(self) -> bool:
        return self.uncertain_count == 0

    def to_rows(self) -> List[dict]:
        return [{'osoba': p, 'dzień': c.day, 'zmiana': c.label, 'start': c.start,
                 'koniec': c.end, 'do_sprawdzenia': c.needs_check, 'odczyt': c.raw}
                for p in self.people for c in self.cells[p]]

    @property
    def errors(self) -> List[dict]:
        # Komórki, których nie udało się pewnie odczytać
        return [{'osoba': p, 'dzień': c.day, 'odczyt': c.raw, 'wynik': c.label}
                for p in self.people for c in self.cells[p] if c.needs_check]

    def to_dict(self) -> Dict[str, Dict[int, dict]]:
        """Słownik roboczy: {osoba: {dzień: {typ, start, koniec, etykieta, blad}}}.

        typ: 'shift' (zmiana), 'off' (wolne), 'leave' (urlop), 'empty' (puste), 'uncertain'.
        """
        return {p: {c.day: {'typ': c.kind, 'start': c.start, 'koniec': c.end,
                            'etykieta': c.label, 'blad': c.needs_check}
                    for c in self.cells[p]}
                for p in self.people}

    def to_simple_dict(self) -> Dict[str, Dict[int, str]]:
        # Wersja skrócona: {osoba: {dzień: '9-17' | 'wolne' | 'urlop' | 'puste' | '?? (...)'}}
        return {p: {c.day: c.label for c in self.cells[p]} for p in self.people}

    def summary(self) -> str:
        # Jednolinijkowe podsumowanie: liczba dni i informacja o błędach
        osoby = ', '.join(self.people)
        err = self.errors
        if not err:
            return f"Przeliczono {self.days} dni ({osoby}). Błędów brak."
        miejsca = '; '.join(f"{e['osoba']} dz. {e['dzień']}" for e in err[:10])
        wiecej = f" (+{len(err) - 10} więcej)" if len(err) > 10 else ''
        return (f"Przeliczono {self.days} dni ({osoby}). "
                f"Do sprawdzenia: {len(err)} - {miejsca}{wiecej}.")

    def save_csv(self, path: str) -> None:
        rows = self.to_rows()
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=';')
            w.writeheader()
            w.writerows(rows)


# --------------------------------------------------------------------------- pliki / OCR

def _imread(path: str) -> Optional[np.ndarray]:
    # cv2.imread nie radzi sobie ze ścieżkami z polskimi znakami na Windowsie
    try:
        data = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except OSError:
        return None


def _imwrite(path: str, img: np.ndarray) -> None:
    ok, buf = cv2.imencode(os.path.splitext(path)[1] or '.png', img)
    if ok:
        buf.tofile(path)


_reader = None


def get_reader(gpu: Optional[bool] = None):
    # EasyOCR ładuje się kilka sekund, więc robimy to raz i trzymamy w pamięci
    global _reader
    if _reader is None:
        import easyocr
        if gpu is None:
            try:
                import torch
                gpu = torch.cuda.is_available()
            except Exception:
                gpu = False
        _reader = easyocr.Reader(['en'], gpu=gpu)
    return _reader


def _prep(crop: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    return cv2.copyMakeBorder(g, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _read_cell(img, y0, y1, x0, x1) -> str:
    m = 2
    crop = img[y0 + m:y1 - m, x0 + m:x1 - m]
    if crop.size == 0:
        return ''
    res = get_reader().readtext(_prep(crop), allowlist='0123456789wWuU')
    res.sort(key=lambda r: r[0][0][1])                    # od góry: start, potem koniec
    return ''.join(t.lower() for _, t, _ in res)


def _read_name(img, y0, y1, x0, x1) -> str:
    crop = img[y0 + 3:y1 - 3, x0 + 3:x1 - 3]
    if crop.size == 0:
        return ''
    litery = 'ABCDEFGHIJKLMNOPRSTUWYZabcdefghijklmnoprstuwyz'
    res = get_reader().readtext(_prep(crop), allowlist=litery)
    tekst = ''.join(t for _, t, _ in res).upper().strip()
    m = difflib.get_close_matches(tekst, IMIONA_ZNANE, n=1, cutoff=0.6)
    return m[0] if m else tekst


def _interpret(day: int, raw: str) -> Cell:
    if not raw:
        return Cell(day, 'empty', 'puste', raw=raw)
    digits = ''.join(c for c in raw if c.isdigit())
    if digits in OPCJE:
        s, e = OPCJE[digits]
        return Cell(day, 'shift', f'{s}-{e}', s, e, raw)
    if not digits:
        if 'u' in raw:
            return Cell(day, 'leave', 'urlop', raw=raw)
        if 'w' in raw:
            return Cell(day, 'off', 'wolne', raw=raw)
    m = difflib.get_close_matches(digits, list(OPCJE), n=1, cutoff=0.5) if digits else []
    if m:
        s, e = OPCJE[m[0]]
        return Cell(day, 'shift', f'{s}-{e}', s, e, raw, guessed=True)
    return Cell(day, 'uncertain', f'?? ({raw})', raw=raw)


# --------------------------------------------------------------------------- siatka

def _line_positions(mask: np.ndarray, axis: int, prog: float) -> List[int]:
    profil = mask.sum(axis=axis).astype(float)
    if profil.max() == 0:
        return []
    idx = np.where(profil > profil.max() * prog)[0]
    grupy = np.split(idx, np.where(np.diff(idx) > 3)[0] + 1)
    return [int(g.mean()) for g in grupy]


def analyze_layout(image_path: str, rotation: Optional[str] = None,
                   prog: float = 0.4) -> Layout:
    # Wykrywa siatkę tabeli i odczytuje imiona. Szybkie - dobre do wypełnienia listy osób w UI
    img = _imread(image_path)
    if img is None:
        raise ScheduleError(f"Nie można wczytać obrazu: {image_path}")
    if rotation:
        img = cv2.rotate(img, _OBROTY[rotation])
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    H, W = gray.shape

    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    poz = cv2.morphologyEx(bw, cv2.MORPH_OPEN,
                           cv2.getStructuringElement(cv2.MORPH_RECT, (max(W // 6, 1), 1)))
    pion = cv2.morphologyEx(bw, cv2.MORPH_OPEN,
                            cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(H // 8, 1))))
    ys = _line_positions(poz, 1, prog)       # góra, pod tytułem, pod nagłówkiem, pod każdą osobą
    xs = _line_positions(pion, 0, prog)      # lewa krawędź, koniec imion, dni..., koniec kolumny X

    n_people, n_days = len(ys) - 3, len(xs) - 3
    dbg = img.copy()
    for y in ys:
        cv2.line(dbg, (0, y), (W, y), (0, 0, 255), 1)
    for x in xs:
        cv2.line(dbg, (x, 0), (x, H), (0, 255, 0), 1)

    if n_people < 1 or not 28 <= n_days <= 31:
        raise ScheduleError(
            f"Nie rozpoznano tabeli grafiku (wykryto {n_people} osób i {n_days} dni). "
            "Sprawdź, czy zdjęcie jest proste i w całości w kadrze.")

    people = [_read_name(img, ys[2 + i], ys[3 + i], xs[0], xs[1]) or f"OSOBA{i + 1}"
              for i in range(n_people)]
    return Layout(img, ys, xs, people, n_days, dbg)


# --------------------------------------------------------------------------- odczyt

def _draw_read_debug(layout: Layout, selected: List[int],
                     cells: Dict[str, List[Cell]]) -> np.ndarray:
    S = 3
    img, ys, xs = layout.image, layout.ys, layout.xs
    H, W = img.shape[:2]
    out = cv2.resize(img, None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC)
    for y in ys:
        cv2.line(out, (0, y * S), (W * S, y * S), (0, 0, 255), 1)
    for x in xs:
        cv2.line(out, (x * S, 0), (x * S, H * S), (0, 200, 0), 1)
    skrot = {'wolne': 'w', 'urlop': 'u', 'puste': '-'}
    for i, imie in enumerate(layout.people):
        yc = (ys[2 + i] + ys[3 + i]) // 2 * S
        cv2.putText(out, imie, (xs[0] * S + 4, yc), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
        if i not in selected:
            continue
        for c in cells[imie]:
            kolor = (0, 140, 255) if c.needs_check else (255, 0, 0)    # pomarańczowy = sprawdź
            cv2.putText(out, skrot.get(c.label, c.label)[:6], (xs[c.day] * S + 3, yc),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, kolor, 1)
    for d in range(1, layout.days + 1):
        cv2.putText(out, str(d), (xs[d] * S + 3, (ys[1] + ys[2]) // 2 * S),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 1)
    return out


def read_schedule(layout: Layout, person: str = "WSZYSCY",
                  progress: Optional[ProgressFn] = None) -> ScheduleResult:
    # OCR komórek wybranej osoby (albo wszystkich, gdy person == 'WSZYSCY')
    person = person.strip().upper()
    if person == "WSZYSCY":
        selected = list(range(len(layout.people)))
    else:
        trafienie = difflib.get_close_matches(person, layout.people, n=1, cutoff=0.6)
        if not trafienie:
            raise ScheduleError(f"Nie znaleziono osoby {person}. "
                                f"Odczytane imiona: {', '.join(layout.people)}")
        selected = [layout.people.index(trafienie[0])]

    ys, xs, img = layout.ys, layout.xs, layout.image
    total, done = len(selected) * layout.days, 0
    cells: Dict[str, List[Cell]] = {}
    for i in selected:
        imie = layout.people[i]
        cells[imie] = []
        for d in range(1, layout.days + 1):
            raw = _read_cell(img, ys[2 + i], ys[3 + i], xs[d], xs[d + 1])
            cells[imie].append(_interpret(d, raw))
            done += 1
            if progress:
                progress(done, total, f"{imie}, dzień {d}")

    return ScheduleResult(layout, [layout.people[i] for i in selected], cells,
                          _draw_read_debug(layout, selected, cells))


def parse_schedule(image_path: str, person: str = "WSZYSCY", rotation: Optional[str] = None,
                   progress: Optional[ProgressFn] = None,
                   debug_dir: Optional[str] = None) -> ScheduleResult:
    # Wszystko naraz: siatka + imiona + OCR. Zapisuje obrazy debugu, jeśli podasz debug_dir
    layout = analyze_layout(image_path, rotation)
    wynik = read_schedule(layout, person, progress)
    if debug_dir:
        os.makedirs(debug_dir, exist_ok=True)
        wynik.grid_debug_path = os.path.join(debug_dir, 'debug_siatka.png')
        wynik.read_debug_path = os.path.join(debug_dir, 'debug_odczyt.png')
        _imwrite(wynik.grid_debug_path, layout.grid_debug)
        _imwrite(wynik.read_debug_path, wynik.read_debug)
    return wynik


if __name__ == "__main__":
    import sys
    sciezka = sys.argv[1] if len(sys.argv) > 1 else 'plan.png'
    osoba = sys.argv[2] if len(sys.argv) > 2 else 'OLA'
    try:
        w = parse_schedule(sciezka, osoba, debug_dir='.')
    except ScheduleError as e:
        raise SystemExit(f"Błąd: {e}")
    grafik = w.to_dict()          # słownik do dalszej pracy
    print(w.summary())