"""Persistencia JSON, acceso por rol y reglas de la agenda de BarberBook."""

from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from hashlib import pbkdf2_hmac
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
import secrets
from tempfile import NamedTemporaryFile
from uuid import uuid4


OPEN_HOUR = 9
CLOSE_HOUR = 19
SLOT_MINUTES = 15
COLLECTIONS = ("clients", "barbers", "services")
CONFIRMED = "Confirmada"
COMPLETED = "Completada"
CANCELLED = "Cancelada"
STATUSES = (CONFIRMED, COMPLETED, CANCELLED)
PASSWORD_ROUNDS = 600_000


class BarberError(Exception):
    """Error que la interfaz puede mostrar directamente."""


def default_data_file():
    override = os.environ.get("BARBERBOOK_DATA_DIR")
    if override:
        return Path(override) / "barberbook.json"
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return base / "BarberBook" / "barberbook.json"


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ROUNDS)
    return f"{salt.hex()}:{digest.hex()}"


def valid_password(password, encoded):
    salt, _ = encoded.split(":", 1)
    return compare_digest(encoded, password_hash(password, bytes.fromhex(salt)))


def booking_bounds(booking):
    start = datetime.fromisoformat(booking["start"])
    return start, start + timedelta(minutes=booking["duration"])


def overlaps(start, end, booking):
    other_start, other_end = booking_bounds(booking)
    return start < other_end and other_start < end


def make_booking(client, barber, service, start, status=CONFIRMED):
    return {
        "id": uuid4().hex,
        "client_id": client["id"],
        "barber_id": barber["id"],
        "service_id": service["id"],
        "client": client["name"],
        "barber": barber["name"],
        "service": service["name"],
        "duration": service["duration"],
        "price": service["price"],
        "start": start.isoformat(timespec="minutes"),
        "status": status,
    }


def seed_data():
    clients = {
        "camila": {"id": "camila", "name": "Camila Reyes", "phone": "", "username": "cliente", "active": True},
        "diego": {"id": "diego", "name": "Diego Soto", "phone": "", "username": "", "active": True},
    }
    barbers = {
        "mateo": {"id": "mateo", "name": "Mateo Silva", "specialty": "Cortes clásicos y degradados", "active": True},
        "lucas": {"id": "lucas", "name": "Lucas Torres", "specialty": "Barba y perfilado", "active": True},
    }
    services = {
        "corte": {"id": "corte", "name": "Corte estándar", "description": "Corte a tijera o máquina, acabado y peinado.", "duration": 45, "price": 12000, "active": True},
        "barba": {"id": "barba", "name": "Perfilado de barba", "description": "Recorte, definición de contornos y aplicación de bálsamo.", "duration": 30, "price": 8000, "active": True},
        "combo": {"id": "combo", "name": "Corte y barba", "description": "Corte completo, perfilado de barba y terminación con productos de cuidado.", "duration": 75, "price": 18000, "active": True},
    }
    today = date.today()
    examples = (
        ("camila", "mateo", "corte", 1, 10, CONFIRMED),
        ("diego", "lucas", "combo", 1, 10, CONFIRMED),
        ("camila", "lucas", "barba", 2, 15, CONFIRMED),
        ("diego", "mateo", "corte", 4, 13, CONFIRMED),
        ("camila", "mateo", "combo", -3, 14, COMPLETED),
        ("camila", "lucas", "barba", -7, 12, CANCELLED),
    )
    bookings = {}
    for client, barber, service, days, hour, status in examples:
        start = datetime.combine(today + timedelta(days=days), time(hour))
        booking = make_booking(clients[client], barbers[barber], services[service], start, status)
        bookings[booking["id"]] = booking
    return {
        "version": 1,
        "clients": clients,
        "barbers": barbers,
        "services": services,
        "bookings": bookings,
        "accounts": {
            "trabajador": {"role": "worker", "name": "Equipo BarberBook", "hash": password_hash("Barbero2026!")},
            "cliente": {"role": "client", "client_id": "camila", "hash": password_hash("Cliente2026!")},
        },
    }


@contextmanager
def file_lock(path):
    """Coordina el acceso al JSON entre varias instancias locales."""
    with path.open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


class BarberBook:
    def __init__(self, path=None, now=datetime.now):
        self.path = Path(path) if path is not None else default_data_file()
        self.now = now

    @contextmanager
    def _data(self, *, write=False):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with file_lock(self.path.with_suffix(".lock")):
                if not self.path.exists():
                    self._save(seed_data())
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or data.get("version") != 1 or any(
                    not isinstance(data.get(key), dict) for key in (*COLLECTIONS, "bookings", "accounts")
                ):
                    raise BarberError("El archivo de datos tiene un formato incompatible.")
                yield data
                if write:
                    self._save(data)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise BarberError(f"No se pudo acceder al archivo de datos ({self.path}). {exc}") from exc

    def _save(self, data):
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as file:
            pending = Path(file.name)
        try:
            with pending.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(pending, self.path)
        finally:
            pending.unlink(missing_ok=True)

    @staticmethod
    def _account(data, username, *, worker=False):
        account = data["accounts"].get(username)
        if account and account["role"] == "client" and not data["clients"][account["client_id"]]["active"]:
            account = None
        if not account or (worker and account["role"] != "worker"):
            raise BarberError("Esta cuenta no tiene acceso a la acción solicitada.")
        return account

    def login(self, username, password):
        username = username.strip().lower()
        with self._data() as data:
            account = data["accounts"].get(username)
            if not account or not valid_password(password, account["hash"]):
                raise BarberError("Usuario o contraseña incorrectos.")
            self._account(data, username)
            return username

    def overview(self, username):
        with self._data() as data:
            account = self._account(data, username)
            worker = account["role"] == "worker"
            result = {
                key: sorted((record for record in data[key].values() if worker or record["active"]),
                            key=lambda record: record["name"].casefold())
                for key in (COLLECTIONS if worker else ("barbers", "services"))
            }
            result["role"] = account["role"]
            result["name"] = account["name"] if worker else data["clients"][account["client_id"]]["name"]
            result["bookings"] = [
                booking for booking in data["bookings"].values()
                if worker or booking["client_id"] == account["client_id"]
            ]
            return result

    def save_record(self, username, collection, values, record_id=None):
        with self._data(write=True) as data:
            self._account(data, username, worker=True)
            if collection not in COLLECTIONS:
                raise BarberError("Categoría desconocida.")
            previous = data[collection].get(record_id, {})
            if record_id and not previous:
                raise BarberError("El registro ya no existe.")
            name = values["name"].strip()
            if not name or len(name) > 70:
                raise BarberError("Ingresa un nombre de entre 1 y 70 caracteres.")
            record = {"id": record_id or uuid4().hex, "name": name, "active": previous.get("active", True)}
            if collection == "clients":
                record["phone"] = values["phone"].strip()
                self._save_client_account(data, record, previous, values)
            elif collection == "barbers":
                record["specialty"] = values["specialty"].strip()
            else:
                record["description"] = values["description"].strip()
                if not record["description"]:
                    raise BarberError("Describe las características del servicio.")
                try:
                    record["price"] = int(values["price"])
                    record["duration"] = int(values["duration"])
                except ValueError as exc:
                    raise BarberError("El precio y la duración deben ser números enteros.") from exc
                if record["price"] < 0 or record["price"] > 999_999_999:
                    raise BarberError("Ingresa un precio en pesos chilenos entre 0 y 999.999.999.")
                if record["duration"] not in range(SLOT_MINUTES, (CLOSE_HOUR - OPEN_HOUR) * 60 + 1, SLOT_MINUTES):
                    raise BarberError("La duración debe ser un múltiplo de 15 entre 15 y 600 minutos.")
            data[collection][record["id"]] = record
            return record

    @staticmethod
    def _save_client_account(data, record, previous, values):
        old_username = previous.get("username", "")
        new_username = values["username"].strip().lower()
        password = values.get("password", "")
        if new_username:
            if not re.fullmatch(r"[a-z0-9_.-]{3,40}", new_username):
                raise BarberError("Usa entre 3 y 40 letras sin tildes, números, puntos, guiones o guiones bajos para el usuario.")
            if new_username != old_username and new_username in data["accounts"]:
                raise BarberError("Ese nombre de usuario ya está en uso.")
            if (password or not old_username) and not 8 <= len(password) <= 128:
                raise BarberError("La contraseña debe tener entre 8 y 128 caracteres.")
            account = data["accounts"].get(old_username, {}).copy()
            if password:
                account["hash"] = password_hash(password)
            account.update(role="client", client_id=record["id"])
            data["accounts"][new_username] = account
        elif password:
            raise BarberError("Ingresa un usuario para asignar la contraseña.")
        if old_username and old_username != new_username:
            del data["accounts"][old_username]
        record["username"] = new_username

    def set_active(self, username, collection, record_id, active):
        with self._data(write=True) as data:
            self._account(data, username, worker=True)
            if collection not in COLLECTIONS or record_id not in data[collection]:
                raise BarberError("El registro ya no existe.")
            relation = {"clients": "client_id", "barbers": "barber_id", "services": "service_id"}[collection]
            if not active and any(
                booking[relation] == record_id and booking["status"] == CONFIRMED
                and booking_bounds(booking)[1] > self.now() for booking in data["bookings"].values()
            ):
                raise BarberError("El registro tiene reservas pendientes. Cancélalas o reprograma antes de archivarlo.")
            data[collection][record_id]["active"] = active

    @staticmethod
    def _booking_records(data, account, client_id, barber_id, service_id, previous=None):
        client_id = account["client_id"] if account["role"] == "client" else client_id
        records = []
        for key, record_id, label in (("clients", client_id, "cliente"), ("barbers", barber_id, "barbero"),
                                       ("services", service_id, "servicio")):
            record = data[key].get(record_id)
            if not record or not record["active"]:
                raise BarberError(f"Selecciona un {label} activo.")
            records.append(record)
        if previous and previous["service_id"] == service_id:
            records[2] = {**records[2], "name": previous["service"], "duration": previous["duration"], "price": previous["price"]}
        return records

    @staticmethod
    def _conflicts(data, client_id, barber_id, start, end, skip=None):
        for booking in data["bookings"].values():
            if booking["id"] == skip or booking["status"] == CANCELLED or not overlaps(start, end, booking):
                continue
            if booking["barber_id"] == barber_id:
                return "El barbero ya tiene una reserva en ese horario. Elige otra hora."
            if booking["client_id"] == client_id:
                return "El cliente ya tiene una reserva en ese horario. Elige otra hora."
        return None

    @staticmethod
    def _editable_booking(data, booking_id, now):
        booking = data["bookings"].get(booking_id)
        if not booking or booking["status"] != CONFIRMED or booking_bounds(booking)[0] <= now:
            raise BarberError("Solo se pueden reprogramar reservas confirmadas que aún no empiezan.")
        return booking

    def available_times(self, username, day, client_id, barber_id, service_id, booking_id=None):
        with self._data() as data:
            account = self._account(data, username, worker=booking_id is not None)
            now = self.now()
            previous = self._editable_booking(data, booking_id, now) if booking_id else None
            client, barber, service = self._booking_records(data, account, client_id, barber_id, service_id, previous)
            duration = timedelta(minutes=service["duration"])
            start = datetime.combine(day, time(OPEN_HOUR))
            closing = datetime.combine(day, time(CLOSE_HOUR))
            times = []
            while start + duration <= closing:
                if start > now and not self._conflicts(data, client["id"], barber["id"], start, start + duration, booking_id):
                    times.append(start.strftime("%H:%M"))
                start += timedelta(minutes=SLOT_MINUTES)
            return times

    def save_booking(self, username, client_id, barber_id, service_id, start, booking_id=None):
        with self._data(write=True) as data:
            account = self._account(data, username, worker=booking_id is not None)
            now = self.now()
            previous = self._editable_booking(data, booking_id, now) if booking_id else None
            client, barber, service = self._booking_records(data, account, client_id, barber_id, service_id, previous)
            end = start + timedelta(minutes=service["duration"])
            if start <= now:
                raise BarberError("El horario debe estar en el futuro.")
            if start.minute % SLOT_MINUTES or start.second or start.microsecond:
                raise BarberError("Selecciona un horario de la lista de disponibilidad.")
            if start.time() < time(OPEN_HOUR) or end > datetime.combine(start.date(), time(CLOSE_HOUR)):
                raise BarberError("La reserva debe quedar entre las 09:00 y las 19:00.")
            conflict = self._conflicts(data, client["id"], barber["id"], start, end, booking_id)
            if conflict:
                raise BarberError(conflict)
            booking = make_booking(client, barber, service, start)
            if previous:
                booking["id"] = previous["id"]
            data["bookings"][booking["id"]] = booking
            return booking

    def set_booking_status(self, username, booking_id, status):
        if status not in (CANCELLED, COMPLETED):
            raise BarberError("Estado de reserva no válido.")
        with self._data(write=True) as data:
            account = self._account(data, username, worker=status == COMPLETED)
            booking = data["bookings"].get(booking_id)
            if not booking or (account["role"] == "client" and booking["client_id"] != account["client_id"]):
                raise BarberError("La reserva no está disponible para esta cuenta.")
            start, end = booking_bounds(booking)
            now = self.now()
            if booking["status"] != CONFIRMED:
                raise BarberError("La reserva ya se cerró.")
            if status == CANCELLED and account["role"] == "client" and start <= now:
                raise BarberError("Solo puedes cancelar tus reservas antes de su inicio.")
            if status == COMPLETED and end > now:
                raise BarberError("Podrás marcar la reserva como completada después de su término.")
            booking["status"] = status
