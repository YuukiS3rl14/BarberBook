# BarberBook

![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Tkinter con Tk 8.6](https://img.shields.io/badge/Tkinter-Tk%208.6-08654D)
![Almacenamiento local en JSON](https://img.shields.io/badge/Datos-JSON-8250DF)
![PyInstaller 6.22.3](https://img.shields.io/badge/PyInstaller-6.22.3-B75517)
![Ejecutable para Windows x64](https://img.shields.io/badge/Windows-x64-0078D4)

Aplicación de escritorio para gestionar reservas de una barbería. Abre **`dist\BarberBook.exe`** con doble clic en Windows. El ejecutable incluye Python y Tkinter. Las dos cuentas de demostración están en [`credenciales_prueba.txt`](credenciales_prueba.txt).

## Uso

- **Trabajador**. Abre la agenda semanal, cambia de semana o filtra por barbero. Puedes crear una reserva desde la agenda o el historial, y abrir una tarjeta o fila para reprogramar, cancelar o completar una reserva. En Administración puedes agregar, editar, archivar y restaurar clientes, barberos y servicios. Para darle acceso a un cliente, agrega un usuario y una contraseña a su ficha.
- **Cliente**. Elige un servicio en el catálogo, selecciona un barbero y consulta los horarios para la fecha elegida. Mis reservas muestra tus citas y permite cancelar las que aún no empiezan.

La agenda usa la fecha y hora local del equipo. Admite reservas todos los días de 09:00 a 19:00, con inicios cada 15 minutos. El sistema rechaza reservas que se superponen para el mismo cliente o barbero. Dos citas con clientes y barberos distintos pueden ocupar el mismo horario. El historial conserva los nombres, la duración y el precio registrados en cada reserva.

El catálogo, las cuentas y las reservas se guardan en `%LOCALAPPDATA%\BarberBook\barberbook.json`. Puedes copiar ese archivo para respaldar los datos. `BARBERBOOK_DATA_DIR` permite usar otra carpeta, por ejemplo, para pruebas aisladas. La aplicación crea los ejemplos y las credenciales cuando inicializa un archivo nuevo. Los roles se aplican dentro de la aplicación. Los permisos del usuario de Windows controlan el acceso directo al archivo JSON.

## Ejecutar y compilar desde el código fuente

Ejecuta estos comandos en PowerShell desde la carpeta del proyecto.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe barberbook.py
```

Este comando vuelve a generar el ejecutable independiente.

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --name BarberBook barberbook.py
```
