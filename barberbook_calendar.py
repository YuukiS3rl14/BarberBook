"""Agenda semanal dibujada en un Canvas de Tkinter."""

from datetime import date, time, timedelta
import tkinter as tk
from tkinter import font, ttk

from barberbook_data import CLOSE_HOUR, COMPLETED, OPEN_HOUR, booking_bounds


DAYS = ("LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB", "DOM")
DAY_HEIGHT = (CLOSE_HOUR - OPEN_HOUR) * 64
GUTTER = 55
TOP = 8
PALETTES = (
    ("#d5eee6", "#197b60", "#104d40"), ("#f5e2d6", "#aa5630", "#703415"),
    ("#e3e8f8", "#526ca7", "#334576"), ("#f7ecd0", "#8f6c22", "#604511"),
)


def day_tracks(bookings):
    """Distribuye cada grupo de reservas simultáneas en columnas paralelas."""
    group = []
    ends = []
    for booking in sorted(bookings, key=lambda item: item["start"]):
        start, end = booking_bounds(booking)
        if ends and max(ends) <= start:
            yield from ((item, track, len(ends)) for item, track in group)
            group, ends = [], []
        track = next((i for i, until in enumerate(ends) if until <= start), len(ends))
        if track == len(ends):
            ends.append(end)
        else:
            ends[track] = end
        group.append((booking, track))
    yield from ((item, track, len(ends)) for item, track in group)


class WeekCanvas(ttk.Frame):
    def __init__(self, parent, monday, bookings, barber_ids, open_booking):
        super().__init__(parent, style="Panel.TFrame")
        self.monday = monday
        self.bookings = bookings
        self.open_booking = open_booking
        self.colors = {key: PALETTES[index % len(PALETTES)] for index, key in enumerate(barber_ids)}
        self.header = tk.Canvas(self, height=58, bg="#ffffff", highlightthickness=0)
        self.board = tk.Canvas(self, bg="#ffffff", highlightthickness=0, takefocus=False)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.board.yview)
        self.board.configure(yscrollcommand=scrollbar.set)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.header.grid(row=0, column=0, sticky="ew")
        self.board.grid(row=1, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.board.bind("<Configure>", self.draw)
        for widget in (self.board, self.header):
            widget.bind("<MouseWheel>", lambda event: self.board.yview_scroll(-int(event.delta / 120), "units"))
        self.todays_date = date.today()
        self.fonts = {
            "day": font.Font(family="Segoe UI", size=8, weight="bold"),
            "date": font.Font(family="Segoe UI", size=15, weight="bold"),
            "hour": font.Font(family="Segoe UI", size=8),
            "name": font.Font(family="Segoe UI", size=8, weight="bold"),
            "detail": font.Font(family="Segoe UI", size=8),
        }

    def draw(self, event):
        width = event.width
        self.header.delete("all")
        self.board.delete("all")
        self.board.configure(scrollregion=(0, 0, width, DAY_HEIGHT + TOP + 16))
        col = (width - GUTTER) / 7
        for index, name in enumerate(DAYS):
            day = self.monday + timedelta(days=index)
            left = GUTTER + index * col
            right = left + col
            active = day == self.todays_date
            background = "#e8f5ef" if active else "#f8f8f4" if index >= 5 else "#ffffff"
            self.header.create_rectangle(left, 0, right, 58, fill=background, outline="")
            self.board.create_rectangle(left, 0, right, DAY_HEIGHT + TOP + 16, fill=background, outline="")
            for canvas, height in ((self.header, 58), (self.board, DAY_HEIGHT + TOP + 16)):
                canvas.create_line(left, 0, left, height, fill="#dfe6de")
            self.header.create_text((left + right) / 2, 15, text=name, fill="#426154", font=self.fonts["day"])
            self.header.create_text((left + right) / 2, 37, text=f"{day.day:02d}",
                                    fill="#087051" if active else "#17312b", font=self.fonts["date"])
        for hour in range(OPEN_HOUR, CLOSE_HOUR + 1):
            y = TOP + (hour - OPEN_HOUR) * 64
            self.board.create_line(GUTTER, y, width, y, fill="#dfe6de")
            self.board.create_text(GUTTER - 9, y + 4, text=f"{hour:02d}:00", anchor="e",
                                   fill="#50655e", font=self.fonts["hour"])
            if hour < CLOSE_HOUR:
                self.board.create_line(GUTTER, y + 32, width, y + 32, fill="#e9eee8", dash=(2, 3))
        by_day = {index: [] for index in range(7)}
        for booking in self.bookings:
            start, _ = booking_bounds(booking)
            index = (start.date() - self.monday).days
            if index in by_day:
                by_day[index].append(booking)
        for index, bookings in by_day.items():
            for booking, track, count in day_tracks(bookings):
                x = GUTTER + index * col + track * col / count
                self.draw_booking(booking, x, col / count)

    def draw_booking(self, booking, x, width):
        start, end = booking_bounds(booking)
        opening = start.replace(hour=OPEN_HOUR, minute=0)
        y = TOP + (start - opening).total_seconds() * 64 / 3600
        bottom = TOP + (end - opening).total_seconds() * 64 / 3600
        tag = booking["id"]
        fill, accent, ink = self.colors.get(booking["barber_id"], PALETTES[0])
        if booking["status"] == COMPLETED:
            fill, accent, ink = "#e9efea", "#6e8878", "#3e564a"
        self.board.create_rectangle(x + 1, y + 1, x + width - 1, bottom - 1, fill=fill, outline="", tags=tag)
        self.board.create_rectangle(x + 1, y + 1, x + 3, bottom - 1, fill=accent, outline="", tags=tag)
        labels = (("name", start.strftime("%H:%M")), ("name", booking["service"]), ("detail", booking["client"]),
                  ("detail", booking["barber"]))
        for index, (style, value) in enumerate(labels):
            ty = y + 2 + index * 15
            if ty + 13 > bottom or width < 21:
                break
            typeface = self.fonts[style]
            display = value
            if typeface.measure(display) > width - 10:
                while display and typeface.measure(display + "…") > width - 10:
                    display = display[:-1]
                display = display + "…" if display else ""
            self.board.create_text(x + 6, ty, text=display, anchor="nw", fill=ink, font=typeface, tags=tag)
        self.board.tag_bind(tag, "<Button-1>", lambda event: self.open_booking(booking))
        self.board.tag_bind(tag, "<Enter>", lambda event: self.board.configure(cursor="hand2"))
        self.board.tag_bind(tag, "<Leave>", lambda event: self.board.configure(cursor=""))
