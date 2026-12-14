# Guía de Respaldos — Minimarket Patty

El sistema realiza respaldos automáticos de la base de datos SQLite en **dos destinos**:
1. **Respaldo local** (en el mismo disco o en una partición dedicada como `D:\Respaldos`).
2. **Respaldo en la nube** en **Google Drive** (carpeta `MinimarketPatty_Respaldos`).

Los respaldos se disparan automáticamente:
- Cada vez que se realiza un **cierre de caja**.
- Una vez al día (respaldo diario automático mientras la app está abierta o al cerrarla).
- De forma **manual** desde el módulo **Respaldos y Config** (solo Administrador).

---

## 1. Cómo crear una partición en Windows 10 para respaldos locales

Si deseas guardar las copias locales en una partición separada (por ejemplo `D:`) para protegerlas en caso de reinstalar Windows:

1. Presiona `Win + X` y abre **Administración de discos** (*Disk Management*).
2. Haz clic derecho sobre el volumen principal (`C:`) y elige **Reducir volumen…**.
3. En *Tamaño del espacio que desea reducir (MB)*, ingresa por ejemplo `10240` (10 GB, más que suficiente para años de respaldos comprimidos) y haz clic en **Reducir**.
4. Aparecerá un bloque de espacio *No asignado*. Haz clic derecho sobre él → **Nuevo volumen simple…**.
5. Sigue el asistente: asigna la letra de unidad (ej. `D:`), elige sistema de archivos **NTFS** y etiqueta `Respaldos`.
6. Abre **Minimarket Patty** como Administrador → menú **Respaldos y Config** → haz clic en **Elegir carpeta** (o escribe `D:\Respaldos`) y presiona **Guardar Configuración**.

> Nota: cambiar la carpeta de respaldo no mueve ni borra los respaldos antiguos que quedaron en la carpeta anterior.

---

## 2. Cómo configurar Google Drive (`credentials.json`)

El respaldo a Google Drive utiliza OAuth 2.0 (aplicación de escritorio) con el permiso mínimo `drive.file` (solo accede a los archivos que la propia app crea).

### Paso 1: Crear el proyecto en Google Cloud
1. Ingresa a [Google Cloud Console](https://console.cloud.google.com/) con la cuenta de Google del minimarket.
2. Crea un proyecto nuevo (por ejemplo, `Minimarket-Patty-Respaldos`).
3. En el menú lateral ve a **APIs y servicios → Biblioteca**, busca **Google Drive API** y haz clic en **Habilitar**.

### Paso 2: Configurar la pantalla de consentimiento OAuth
1. Ve a **APIs y servicios → Pantalla de consentimiento de OAuth** (o *Google Auth Platform → Branding / Audience*).
2. Selecciona tipo **Externo** (si es una cuenta Gmail personal).
3. Completa el nombre de la app (`Minimarket Patty`) y el correo de contacto.
4. En **Usuarios de prueba (Test users)**, agrega el **correo de Gmail del local** que se usará para guardar los respaldos. (Mientras la app esté en modo *Pruebas*, solo los correos listados aquí pueden autorizarla, sin necesidad de verificación pública de Google).

### Paso 3: Crear las credenciales de escritorio
1. Ve a **APIs y servicios → Credenciales → Crear credenciales → ID de cliente de OAuth**.
2. En *Tipo de aplicación*, elige **Aplicación de escritorio** (*Desktop app*).
3. Ponle un nombre (ej. `PC Caja Minimarket`) y haz clic en **Crear**.
4. Descarga el archivo JSON y renómbralo a **`credentials.json`**.

### Paso 4: Instalar `credentials.json` y conectar
1. Presiona `Win + R`, escribe `%APPDATA%\MinimarketPatty` y presiona Enter.
2. Copia el archivo **`credentials.json`** dentro de esa carpeta.
3. Abre **Minimarket Patty** → **Respaldos y Config** → haz clic en **Conectar Google Drive**.
4. Se abrirá tu navegador para iniciar sesión en Google y autorizar el acceso.
5. Una vez autorizado, el token queda guardado en `%APPDATA%\MinimarketPatty\token.json` y los respaldos se subirán automáticamente.

> Si el computador se queda sin internet, el respaldo local se crea igualmente y el archivo queda en cola para subirse automáticamente a Google Drive en cuanto vuelva la conexión.
