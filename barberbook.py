"""Interfaz de escritorio de BarberBook."""

from datetime import date, datetime, timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from barberbook_calendar import WeekCanvas
from barberbook_data import (
    BarberBook, BarberError, CANCELLED, COMPLETED, CONFIRMED, STATUSES, booking_bounds,
)


BG = "#f3f5ef"
PAPER = "#ffffff"
INK = "#172e28"
MUTED = "#4f655c"
DARK = "#102c25"
LIGHT = "#e9f3ec"
ACCENT = "#08654d"
ERROR = "#a52e36"
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
FIELDS = {
    "clients": ("Clientes", "cliente", (("name", "Nombre"), ("phone", "Teléfono (opcional)"),
                                        ("username", "Usuario de acceso (opcional)"), ("password", "Contraseña (8 a 128 caracteres)"))),
    "barbers": ("Barberos", "barbero", (("name", "Nombre"), ("specialty", "Especialidad"))),
    "services": ("Servicios", "servicio", (("name", "Nombre"), ("description", "Características"),
                                           ("duration", "Duración en minutos"), ("price", "Precio en pesos chilenos"))),
}


def money(price):
    return f"${price:,}".replace(",", ".")


def day_text(day):
    return day.strftime("%d/%m/%Y")


def monday_for(day):
    return day - timedelta(days=day.weekday())


def week_label(monday):
    sunday = monday + timedelta(days=6)
    if monday.month == sunday.month:
        return f"{monday.day}–{sunday.day} de {MONTHS[sunday.month - 1]} de {sunday.year}"
    first_year = f" de {monday.year}" if monday.year != sunday.year else ""
    return f"{monday.day} de {MONTHS[monday.month - 1]}{first_year} – {sunday.day} de {MONTHS[sunday.month - 1]} de {sunday.year}"


def label(parent, text, size=11, color=INK, bg=BG, bold=False, **options):
    return tk.Label(parent, text=text, bg=bg, fg=color, anchor="w", justify="left",
                    font=("Segoe UI", size, "bold" if bold else "normal"), **options)


def button(parent, text, command, kind="Plain"):
    return ttk.Button(parent, text=text, command=command, style=f"{kind}.TButton")


def table(parent, columns):
    panel = ttk.Frame(parent, style="Panel.TFrame")
    tree = ttk.Treeview(panel, columns=[column[0] for column in columns], show="headings", selectmode="browse")
    for key, title, width in columns:
        tree.heading(key, text=title, anchor="w")
        tree.column(key, width=width, minwidth=45, anchor="w")
    scroll = ttk.Scrollbar(panel, orient="vertical", command=tree.yview)
    horizontal = ttk.Scrollbar(panel, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
    panel.rowconfigure(0, weight=1)
    panel.columnconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew")
    scroll.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    tree.tag_configure("alternate", background="#f4f7f3")
    return panel, tree


def combo_labels(records):
    names = [item["name"] for item in records]
    return [f"{name} ({item['id'][:6]})" if names.count(name) > 1 else name for name, item in zip(names, records)]


class BarberApp:
    def __init__(self, root, store):
        self.root = root
        self.store = store
        root.title("BarberBook")
        root.configure(bg=BG)
        root.minsize(880, 650)
        width = min(1200, root.winfo_screenwidth() - 36)
        height = min(820, root.winfo_screenheight() - 100)
        root.geometry(f"{width}x{height}")
        self.style()
        self.login_screen()

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=INK)
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PAPER)
        for name, bg, fg, hover in (
            ("Primary", ACCENT, PAPER, "#07543f"), ("Plain", PAPER, INK, "#e5eee7"),
            ("Selected", "#d8ebe0", "#124534", "#c6e3d3"),
            ("Nav", DARK, "#d0e3d7", "#214b3e"), ("NavOn", "#25654f", PAPER, "#2d745c"),
        ):
            variant = f"{name}.TButton"
            style.configure(variant, background=bg, foreground=fg, bordercolor=bg,
                            darkcolor=bg, lightcolor=bg, focuscolor=fg, padding=(12, 8),
                            font=("Segoe UI", 10, "bold"), anchor="w" if name.startswith("Nav") else "center")
            style.map(variant, background=[("pressed", hover), ("active", hover)],
                      foreground=[("disabled", "#7d8a82")])
        style.configure("TEntry", padding=6, fieldbackground=PAPER, bordercolor="#a9bbb0")
        style.configure("TCombobox", padding=5, fieldbackground=PAPER, bordercolor="#a9bbb0", arrowsize=14)
        style.map("TCombobox", fieldbackground=[("readonly", PAPER)])
        style.configure("Treeview", background=PAPER, fieldbackground=PAPER, rowheight=33,
                        borderwidth=0, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#e8efe9", foreground=INK,
                        padding=(7, 8), font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#c8e6d7")], foreground=[("selected", INK)])
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def login_screen(self):
        self.clear()
        self.username = None
        window = tk.Frame(self.root, bg=BG)
        window.pack(fill="both", expand=True, padx=40, pady=44)
        window.columnconfigure(0, weight=1, uniform="login")
        window.columnconfigure(1, weight=1, uniform="login")
        window.rowconfigure(0, weight=1)
        brand = tk.Frame(window, bg=DARK)
        brand.grid(row=0, column=0, sticky="nsew")
        story = tk.Frame(brand, bg=DARK)
        story.place(relx=0.12, rely=0.43, anchor="w", relwidth=0.77)
        label(story, "✂", 34, "#a5e2c3", DARK).pack(anchor="w")
        label(story, "BarberBook", 33, PAPER, DARK, True).pack(anchor="w", pady=(12, 10))
        label(story, "Agenda de la barbería", 16, "#d5e7de", DARK).pack(anchor="w")
        area = tk.Frame(window, bg=PAPER)
        area.grid(row=0, column=1, sticky="nsew")
        form = tk.Frame(area, bg=PAPER)
        form.place(relx=0.14, rely=0.5, relwidth=0.72, anchor="w")
        label(form, "Iniciar sesión", 25, bg=PAPER, bold=True).pack(anchor="w", pady=(0, 22))
        label(form, "Usuario", bg=PAPER, bold=True).pack(anchor="w", pady=(0, 5))
        user = ttk.Entry(form)
        user.pack(fill="x", pady=(0, 14))
        label(form, "Contraseña", bg=PAPER, bold=True).pack(anchor="w", pady=(0, 5))
        password = ttk.Entry(form, show="•")
        password.pack(fill="x")
        error = label(form, "", 10, ERROR, PAPER)
        error.pack(fill="x", pady=(5, 8))
        form.bind("<Configure>", lambda event: error.configure(wraplength=event.width))

        def enter(event=None):
            try:
                username = self.store.login(user.get(), password.get())
                self.data = self.store.overview(username)
            except BarberError as exc:
                error.configure(text=str(exc))
                return
            self.username = username
            self.worker = self.data["role"] == "worker"
            self.week = monday_for(date.today())
            upcoming = sorted(item["start"] for item in self.data["bookings"] if item["status"] == CONFIRMED
                              and booking_bounds(item)[0].date() >= date.today())
            if upcoming and not any(self.week <= datetime.fromisoformat(item).date() < self.week + timedelta(days=7) for item in upcoming):
                self.week = monday_for(datetime.fromisoformat(upcoming[0]).date())
            self.barber_filter = None
            self.admin_section = "clients"
            self.show("calendar" if self.worker else "services")

        button(form, "Entrar", enter, "Primary").pack(fill="x")
        user.bind("<Return>", lambda event: password.focus_set())
        password.bind("<Return>", enter)
        self.root.after_idle(user.focus_set)

    def show(self, page, notice=""):
        try:
            self.data = self.store.overview(self.username)
        except BarberError as exc:
            messagebox.showerror("BarberBook", str(exc), parent=self.root)
            self.login_screen()
            return
        self.page = page
        self.clear()
        nav = tk.Frame(self.root, bg=DARK, width=175)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        label(nav, "✂  BarberBook", 15, PAPER, DARK, True).pack(anchor="w", padx=15, pady=(24, 3))
        label(nav, "Espacio de trabajo" if self.worker else "Área de cliente", 9, "#b6d1c1", DARK).pack(anchor="w", padx=17)
        pages = (("calendar", "Calendario"), ("history", "Historial"), ("admin", "Administración")) if self.worker else (
            ("services", "Servicios"), ("history", "Mis reservas"))
        links = tk.Frame(nav, bg=DARK)
        links.pack(fill="x", padx=11, pady=30)
        for key, title in pages:
            button(links, title, lambda selected=key: self.show(selected), "NavOn" if key == page else "Nav").pack(fill="x", pady=3)
        button(nav, "Cerrar sesión", self.login_screen, "Nav").pack(side="bottom", fill="x", padx=11, pady=15)
        label(nav, self.data["name"], 9, "#d6e9dd", DARK, True, wraplength=146).pack(side="bottom", anchor="w", padx=17)

        body = ttk.Frame(self.root, padding=(24, 19, 24, 15))
        body.pack(side="left", fill="both", expand=True)
        title, description = {
            "calendar": ("Agenda semanal", "Revisa la disponibilidad y abre una reserva para ver su detalle."),
            "history": ("Historial de reservas", "Consulta las reservas por fecha y estado.") if self.worker else
                       ("Mis reservas", "Consulta próximas citas, reservas completadas y cancelaciones."),
            "admin": ("Administración", "Gestiona los clientes, los barberos y el catálogo de servicios."),
            "services": ("Servicios", "Elige un servicio para consultar los horarios disponibles."),
        }[page]
        header = ttk.Frame(body)
        header.pack(fill="x", pady=(0, 14))
        label(header, title, 25, bold=True).pack(side="left")
        if page in ("calendar", "history"):
            button(header, "+  Nueva reserva", self.booking_form, "Primary").pack(side="right", pady=3)
        label(body, description, 10, MUTED, wraplength=600).pack(fill="x", pady=(0, 13))
        if notice:
            label(body, notice, 10, ACCENT, LIGHT, bold=True, padx=10, pady=5).pack(fill="x", pady=(0, 10))
        {"calendar": self.calendar, "history": self.history, "admin": self.admin, "services": self.services}[page](body)

    def calendar(self, body):
        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 9))
        for title, width, target in (("‹", 3, self.week - timedelta(days=7)), ("Hoy", 5, monday_for(date.today())),
                                     ("›", 3, self.week + timedelta(days=7))):
            control = button(toolbar, title, lambda selected=target: self.open_week(selected))
            control.configure(width=width)
            control.pack(side="left", padx=(0, 4))
        label(toolbar, week_label(self.week), 11, bold=True).pack(side="left", padx=10)
        barbers = self.data["barbers"]
        ids = [None] + [item["id"] for item in barbers]
        selector = ttk.Combobox(toolbar, values=["Todos los barberos"] + combo_labels(barbers), state="readonly", width=18)
        selector.pack(side="right")
        selector.current(ids.index(self.barber_filter) if self.barber_filter in ids else 0)

        def filter_barber(event):
            self.barber_filter = ids[selector.current()]
            self.show("calendar")

        selector.bind("<<ComboboxSelected>>", filter_barber)
        end = self.week + timedelta(days=7)
        bookings = [item for item in self.data["bookings"] if self.week <= booking_bounds(item)[0].date() < end
                    and item["status"] != CANCELLED and self.barber_filter in (None, item["barber_id"])]
        summary = f"{len(bookings)} {'reserva' if len(bookings) == 1 else 'reservas'} en la semana"
        legend = ttk.Frame(body)
        legend.pack(fill="x", pady=(0, 8))
        label(legend, summary if bookings else "Sin reservas para esta semana.", 10, MUTED).pack(side="left")
        if bookings:
            label(legend, "Completadas", 9, "#3e564a", "#e9efea", padx=6, pady=2).pack(side="right")
            label(legend, "Confirmadas por barbero", 9, MUTED).pack(side="right", padx=8)
        panel = tk.Frame(body, bg="#dce5da", padx=1, pady=1)
        panel.pack(fill="both", expand=True)
        WeekCanvas(panel, self.week, bookings, ids[1:], self.booking_detail).pack(fill="both", expand=True)

    def open_week(self, monday):
        self.week = monday
        self.show("calendar")

    def services(self, body):
        services = self.data["services"]
        if not services:
            label(body, "No hay servicios disponibles por el momento.", color=MUTED).pack(anchor="w")
            return
        viewport = ttk.Frame(body)
        viewport.pack(fill="both", expand=True)
        canvas = tk.Canvas(viewport, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(viewport, command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        cards = ttk.Frame(canvas)
        slot = canvas.create_window(0, 0, window=cards, anchor="nw")
        cards.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))

        def scroll(event):
            canvas.yview_scroll(-int(event.delta / 120), "units")

        canvas.bind("<MouseWheel>", scroll)
        for service in services:
            card = tk.Frame(cards, bg=PAPER, padx=17, pady=15, highlightthickness=1, highlightbackground="#dce5da")
            card.pack(fill="x", pady=(0, 10))
            card.columnconfigure(0, weight=1)
            title = label(card, service["name"], 15, bg=PAPER, bold=True)
            title.grid(row=0, column=0, sticky="ew", padx=(0, 15))
            description = label(card, service["description"], 10, MUTED, PAPER)
            description.grid(row=1, column=0, sticky="ew", padx=(0, 15), pady=(3, 7))
            meta = label(card, f"{service['duration']} min   ·   {money(service['price'])} CLP", 10, ACCENT, PAPER, True)
            meta.grid(row=2, column=0, sticky="w")
            reserve = button(card, "Reservar", lambda selected=service["id"]: self.booking_form(service_id=selected), "Primary")
            reserve.grid(row=0, column=1, rowspan=3, sticky="e")
            card.bind("<Configure>", lambda event, first=title, second=description: self.wrap_card(event.width, first, second))
            reserve.bind("<FocusIn>", lambda event, item=card: self.reveal_card(canvas, cards, item))
            for control in (card, title, description, meta, reserve):
                control.bind("<MouseWheel>", scroll)

    @staticmethod
    def wrap_card(width, *labels):
        for item in labels:
            item.configure(wraplength=max(100, width - 145))

    @staticmethod
    def reveal_card(canvas, cards, card):
        if card.winfo_y() < canvas.canvasy(0) or card.winfo_y() + card.winfo_height() > canvas.canvasy(canvas.winfo_height()):
            canvas.yview_moveto(card.winfo_y() / max(1, cards.winfo_height()))

    def history(self, body):
        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 10))
        label(toolbar, "Buscar", 10, bold=True).pack(side="left", padx=(0, 7))
        query = tk.StringVar()
        ttk.Entry(toolbar, textvariable=query, width=24).pack(side="left", padx=(0, 12))
        status = ttk.Combobox(toolbar, values=("Todos los estados", *STATUSES), state="readonly", width=17)
        status.current(0)
        status.pack(side="left")
        button(toolbar, "Ver detalle", lambda: details()).pack(side="right")
        columns = [("date", "Fecha y hora", 130), ("service", "Servicio", 126), ("barber", "Barbero", 116),
                   ("price", "Precio (CLP)", 85), ("status", "Estado", 94)]
        if self.worker:
            columns.insert(2, ("client", "Cliente", 110))
        panel, tree = table(body, columns)
        panel.pack(fill="both", expand=True)
        count = label(body, "", 10, MUTED)
        count.pack(fill="x", pady=(8, 0))
        bookings = {item["id"]: item for item in self.data["bookings"]}

        def render(*args):
            tree.delete(*tree.get_children())
            rows = 0
            for item in sorted(bookings.values(), key=lambda row: row["start"], reverse=True):
                start, _ = booking_bounds(item)
                stamp = f"{day_text(start)}  {start:%H:%M}"
                names = f"{stamp} {item['service']} {item['barber']} {item['client']}".casefold()
                if (status.current() and item["status"] != status.get()) or query.get().strip().casefold() not in names:
                    continue
                values = {**item, "date": stamp, "price": money(item["price"])}
                tree.insert("", "end", iid=item["id"], values=[values[key] for key, _, _ in columns],
                            tags=("alternate",) if rows % 2 else ())
                rows += 1
            count.configure(text=f"Reservas visibles: {rows}" if rows else "No hay reservas que coincidan con la búsqueda.")

        def details(event=None):
            if tree.selection():
                self.booking_detail(bookings[tree.selection()[0]])
            else:
                count.configure(text="Selecciona una reserva para ver el detalle.")

        render()
        query.trace_add("write", render)
        status.bind("<<ComboboxSelected>>", render)
        tree.bind("<Double-1>", lambda event: details() if tree.identify_row(event.y) else None)
        tree.bind("<Return>", details)

    def admin(self, body):
        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 10))
        for key, (title, _, _) in FIELDS.items():
            kind = "Selected" if self.admin_section == key else "Plain"
            button(toolbar, title, lambda section=key: self.switch_admin(section), kind).pack(side="left", padx=(0, 5))
        section = self.admin_section
        _, name, _ = FIELDS[section]
        button(toolbar, f"+  Agregar {name}", lambda: self.record_form(section), "Primary").pack(side="right")
        columns = {
            "clients": [("phone", "Teléfono", 110), ("username", "Usuario", 115)],
            "barbers": [("specialty", "Especialidad", 280)],
            "services": [("description", "Características", 245), ("duration", "Minutos", 70), ("price", "Precio (CLP)", 86)],
        }[section]
        columns = [("name", "Nombre", 140), *columns, ("state", "Estado", 84)]
        panel, tree = table(body, columns)
        panel.pack(fill="both", expand=True)
        records = {record["id"]: record for record in self.data[section]}
        for index, record in enumerate(records.values()):
            values = {**record, "state": "Activo" if record["active"] else "Archivado"}
            if section == "services":
                values["price"] = money(record["price"])
            tree.insert("", "end", iid=record["id"], values=[values[key] for key, _, _ in columns],
                        tags=("alternate",) if index % 2 else ())
        footer = ttk.Frame(body)
        footer.pack(fill="x", pady=(10, 0))
        hint = label(footer, "Selecciona un registro para editarlo." if records else f"Agrega tu primer {name}.", 10, MUTED)
        hint.pack(side="left")

        def edit(event=None):
            if tree.selection():
                self.record_form(section, records[tree.selection()[0]])

        def archive():
            if not tree.selection():
                return
            record = records[tree.selection()[0]]
            active = not record["active"]
            verb = "Restaurar" if active else "Archivar"
            if not messagebox.askyesno(verb, f"¿{verb} el registro «{record['name']}»?", parent=self.root):
                return
            try:
                self.store.set_active(self.username, section, record["id"], active)
            except BarberError as exc:
                messagebox.showerror(verb, str(exc), parent=self.root)
                return
            self.show("admin", "Registro restaurado." if active else "Registro archivado.")

        archive_button = button(footer, "Archivar", archive)
        archive_button.pack(side="right", padx=(5, 0))
        edit_button = button(footer, "Editar", edit)
        edit_button.pack(side="right")

        def update_actions(event=None):
            current = tree.selection()
            state = "normal" if current else "disabled"
            edit_button.configure(state=state)
            archive_button.configure(state=state, text="Restaurar" if current and not records[current[0]]["active"] else "Archivar")

        update_actions()
        tree.bind("<<TreeviewSelect>>", update_actions)
        tree.bind("<Double-1>", lambda event: edit() if tree.identify_row(event.y) else None)
        tree.bind("<Return>", edit)

    def switch_admin(self, section):
        self.admin_section = section
        self.show("admin")

    def dialog(self, title):
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=PAPER)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.withdraw()
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        panel = tk.Frame(dialog, bg=PAPER, padx=24, pady=19)
        panel.pack(fill="both", expand=True)
        label(panel, title, 21, bg=PAPER, bold=True).pack(fill="x", pady=(0, 14))
        return dialog, panel

    def open_dialog(self, dialog, focus):
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

        def take_focus(event):
            if event.widget == dialog:
                dialog.grab_set()
                focus.focus_set()

        dialog.bind("<Map>", take_focus)
        dialog.deiconify()

    @staticmethod
    def dialog_error(panel):
        error = label(panel, "", 10, ERROR, PAPER, wraplength=373)
        error.pack(fill="x", pady=(3, 6))
        return error

    @staticmethod
    def dialog_actions(panel, dialog, save_label, save):
        actions = tk.Frame(panel, bg=PAPER)
        actions.pack(fill="x", pady=(4, 0))
        commit = button(actions, save_label, save, "Primary")
        commit.pack(side="right")
        button(actions, "Volver", dialog.destroy).pack(side="right", padx=(0, 6))
        return commit

    def record_form(self, collection, record=None):
        _, name, fields = FIELDS[collection]
        dialog, panel = self.dialog(f"{'Editar' if record else 'Agregar'} {name}")
        entries = {}
        for key, field in fields:
            label(panel, field, 10, bg=PAPER, bold=True).pack(fill="x", pady=(0, 4))
            entry = ttk.Entry(panel, width=44, show="•" if key == "password" else "")
            entry.pack(fill="x", pady=(0, 9))
            entries[key] = entry
            if record and key in record:
                entry.insert(0, record[key])
        if collection == "clients" and record and record["username"]:
            label(panel, "Deja la contraseña vacía para conservar la actual.", 9, MUTED, PAPER).pack(fill="x")
        error = self.dialog_error(panel)

        def save(event=None):
            try:
                self.store.save_record(self.username, collection, {key: entry.get() for key, entry in entries.items()},
                                       record["id"] if record else None)
            except BarberError as exc:
                error.configure(text=str(exc))
                return
            dialog.destroy()
            self.show("admin", "Cambios guardados." if record else "Registro agregado.")

        self.dialog_actions(panel, dialog, "Guardar", save)
        dialog.bind("<Return>", save)
        self.open_dialog(dialog, entries["name"])

    def booking_form(self, service_id=None, booking=None):
        try:
            self.data = self.store.overview(self.username)
        except BarberError as exc:
            messagebox.showerror("Reservas", str(exc), parent=self.root)
            return
        groups = {key: [record for record in self.data[key] if record["active"]] for key in
                  (("clients", "barbers", "services") if self.worker else ("barbers", "services"))}
        if any(not records for records in groups.values()):
            text = "Agrega clientes, barberos y servicios activos desde Administración." if self.worker else "Por el momento no hay barberos o servicios disponibles."
            messagebox.showinfo("Reservas", text, parent=self.root)
            return

        dialog, panel = self.dialog("Reprogramar reserva" if booking else "Nueva reserva")
        selections = {}
        if booking:
            previous, _ = booking_bounds(booking)
        else:
            previous = None
        for group, title, field in (("clients", "Cliente", "client_id"), ("barbers", "Barbero", "barber_id"),
                                    ("services", "Servicio", "service_id")):
            if group not in groups:
                continue
            label(panel, title, 10, bg=PAPER, bold=True).pack(fill="x", pady=(0, 4))
            records = groups[group]
            selected_id = booking[field] if booking else service_id if group == "services" else None
            selector = ttk.Combobox(panel, values=combo_labels(records), width=43, state="readonly")
            selector.current(next((index for index, item in enumerate(records) if item["id"] == selected_id), 0))
            selector.pack(fill="x", pady=(0, 9))
            selections[group] = selector

        summary = label(panel, "", 10, ACCENT, PAPER, True)
        summary.pack(fill="x", pady=(0, 11))
        date_row = tk.Frame(panel, bg=PAPER)
        date_row.pack(fill="x", pady=(0, 9))
        label(date_row, "Fecha (DD/MM/AAAA)", 10, bg=PAPER, bold=True).pack(anchor="w", pady=(0, 4))
        date_value = tk.StringVar(value=day_text(previous.date() if previous else max(date.today(), self.week) if self.page == "calendar" else date.today()))
        entry = ttk.Entry(date_row, width=18, textvariable=date_value)
        entry.pack(side="left", padx=(0, 8))
        button(date_row, "Ver horarios", lambda: refresh(keep_time=True)).pack(side="left")
        label(panel, "Hora disponible", 10, bg=PAPER, bold=True).pack(fill="x", pady=(0, 4))
        hours = ttk.Combobox(panel, state="readonly")
        hours.pack(fill="x")
        error = self.dialog_error(panel)
        booking_id = booking["id"] if booking else None

        def ids():
            return {key: groups[key][selector.current()]["id"] for key, selector in selections.items()}

        def parse_day():
            try:
                return datetime.strptime(date_value.get().strip(), "%d/%m/%Y").date()
            except ValueError as exc:
                raise BarberError("Ingresa una fecha válida con el formato DD/MM/AAAA.") from exc

        def refresh(event=None, keep_time=False):
            selected = ids()
            service = groups["services"][selections["services"].current()]
            if booking and booking["service_id"] == service["id"]:
                service = booking
            summary.configure(text=f"{service['duration']} min   ·   {money(service['price'])} CLP")
            current = hours.get() if keep_time else ""
            hours.set("")
            hours.configure(values=())
            commit.state(["disabled"])
            try:
                times = self.store.available_times(self.username, parse_day(), selected.get("clients"), selected["barbers"],
                                                   selected["services"], booking_id)
            except BarberError as exc:
                error.configure(text=str(exc))
                return
            if not times:
                error.configure(text="No hay horas disponibles. Prueba con otra fecha o barbero.")
                return
            hours.configure(values=times)
            hours.set(current if current in times else times[0])
            error.configure(text="")
            commit.state(["!disabled"])

        def save():
            try:
                selected = ids()
                if not hours.get():
                    raise BarberError("Consulta los horarios y elige una hora disponible.")
                start = datetime.combine(parse_day(), datetime.strptime(hours.get(), "%H:%M").time())
                self.store.save_booking(self.username, selected.get("clients"), selected["barbers"], selected["services"], start, booking_id)
            except BarberError as exc:
                refresh(keep_time=True)
                error.configure(text=str(exc))
                return
            dialog.destroy()
            if self.page == "calendar":
                self.week = monday_for(start.date())
                if self.barber_filter and self.barber_filter != selected["barbers"]:
                    self.barber_filter = selected["barbers"]
            notice = "Reserva reprogramada." if booking else "Reserva confirmada."
            self.show(self.page if self.worker else "history", notice)

        commit = self.dialog_actions(panel, dialog, "Guardar cambios" if booking else "Confirmar reserva", save)

        def clear_time(*args):
            hours.set("")
            hours.configure(values=())
            commit.state(["disabled"])
            error.configure(text="")

        date_value.trace_add("write", clear_time)
        entry.bind("<Return>", refresh)
        for selector in selections.values():
            selector.bind("<<ComboboxSelected>>", refresh)
        if previous:
            hours.set(previous.strftime("%H:%M"))
        refresh(keep_time=True)
        self.open_dialog(dialog, entry)

    def booking_detail(self, booking):
        dialog, panel = self.dialog("Detalle de reserva")
        start, end = booking_bounds(booking)
        label(panel, booking["service"], 16, bg=PAPER, bold=True, wraplength=360).pack(fill="x", pady=(0, 8))
        label(panel, f"{day_text(start)}  ·  {start:%H:%M}–{end:%H:%M}", 12, ACCENT, PAPER, True).pack(fill="x", pady=(0, 13))
        items = [("Barbero", booking["barber"]), ("Precio", f"{money(booking['price'])} CLP"), ("Estado", booking["status"])]
        if self.worker:
            items.insert(0, ("Cliente", booking["client"]))
        for title, value in items:
            label(panel, f"{title}  ·  {value}", 11, bg=PAPER, wraplength=360).pack(fill="x", pady=(0, 5))
        error = self.dialog_error(panel)

        def update(status):
            if status == CANCELLED and not messagebox.askyesno("Cancelar reserva", "¿Confirmas la cancelación de la reserva?", parent=dialog):
                return
            try:
                self.store.set_booking_status(self.username, booking["id"], status)
            except BarberError as exc:
                error.configure(text=str(exc))
                return
            dialog.destroy()
            notice = "Reserva cancelada." if status == CANCELLED else "Reserva completada."
            self.show(self.page, notice)

        def edit():
            dialog.destroy()
            self.booking_form(booking=booking)

        actions = tk.Frame(panel, bg=PAPER)
        actions.pack(fill="x", pady=(5, 0))
        close = button(actions, "Cerrar", dialog.destroy)
        close.pack(side="right")
        now = self.store.now()
        if booking["status"] == CONFIRMED:
            if self.worker or start > now:
                button(actions, "Cancelar reserva", lambda: update(CANCELLED)).pack(side="left", padx=(0, 5))
            if self.worker and start > now:
                button(actions, "Reprogramar", edit, "Primary").pack(side="left", padx=(0, 5))
            if self.worker and end <= now:
                button(actions, "Marcar completada", lambda: update(COMPLETED), "Primary").pack(side="left", padx=(0, 5))
        self.open_dialog(dialog, close)


def main():
    root = tk.Tk()
    BarberApp(root, BarberBook())
    root.mainloop()


if __name__ == "__main__":
    main()
