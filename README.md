# Agente USB Local

Aplicación portátil para Windows que ejecuta un asistente de inteligencia artificial
completamente local, sin internet, y conserva en la memoria USB sus conversaciones,
documentos y grafo de conocimiento.

## Características

- Inferencia local mediante `llama.cpp` y modelos GGUF.
- Selección automática del modelo según la memoria RAM disponible.
- Interfaz de escritorio para conversar e importar documentos.
- Consulta de PDF, Word, Excel, CSV, TXT, Markdown e imágenes escaneadas.
- OCR local opcional con Tesseract.
- Base SQLite con búsqueda de texto completo, conversaciones, nodos y relaciones.
- Servidor MCP local con herramientas de lectura y escritura controlada.
- Rutas relativas: la información permanece dentro de la memoria USB.
- Sin telemetría ni llamadas de red externas durante la ejecución.

> [!WARNING]
> Esta edición guarda los datos **sin cifrado**, según el requisito del proyecto.
> Cualquier persona con acceso físico a la memoria podrá leer la información.
> No guarde contraseñas, claves API ni datos que requieran protección criptográfica.

## Arquitectura

```text
INICIAR AGENTE.exe
  ├─ Interfaz Tkinter
  ├─ Orquestador RAG
  ├─ llama-server (solo 127.0.0.1)
  ├─ MCP local (STDIO)
  └─ SQLite
       ├─ documentos y fragmentos
       ├─ conversaciones
       └─ nodos y relaciones
```

## Requisitos del equipo de preparación

- Windows 10 u 11 de 64 bits.
- PowerShell 5.1 o posterior.
- Python 3.11 o posterior para compilar el ejecutable.
- Una memoria USB 3.2 de 128 GB, preferiblemente formateada en exFAT o NTFS.

El equipo donde se use la memoria no necesita Python ni conexión a internet.

## Desarrollo

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m agent_usb
```

Las pruebas no requieren modelos ni Tesseract:

```powershell
pytest
```

## Preparar la memoria USB

1. Compile la aplicación:

   ```powershell
   .\scripts\build_windows.ps1
   ```

2. Prepare la memoria, por ejemplo en `E:`:

   ```powershell
   .\scripts\prepare_usb.ps1 -UsbDrive E:
   ```

   El script copia la aplicación, descarga el runtime oficial de `llama.cpp` y
   permite descargar los modelos definidos en `config/models.toml`. La descarga
   se hace únicamente durante la preparación; después el agente funciona offline.

3. Para OCR, copie una distribución portátil de Tesseract en:

   ```text
   E:\AGENTE_USB\runtime\tesseract\tesseract.exe
   ```

   y los datos de idioma español en `runtime\tesseract\tessdata\spa.traineddata`.

4. Expulse la memoria de forma segura. En otro computador, abra:

   ```text
   E:\AGENTE_USB\INICIAR AGENTE.exe
   ```

Windows no permite garantizar la ejecución automática silenciosa de programas
desde una memoria extraíble. El usuario debe abrir el ejecutable.

## Modelos

La configuración incluye tres niveles:

| RAM detectada | Modelo sugerido | Uso |
|---:|---|---|
| Menos de 8 GB | Qwen3 1.7B Q8 | Modo liviano |
| 8–15 GB | Qwen3 4B Q4 | Modo estándar |
| 16 GB o más | Qwen3 8B Q4 | Modo completo |

Si el modelo ideal no está instalado, se selecciona el modelo disponible más
pequeño. Los archivos GGUF no se almacenan en Git debido a su tamaño.

## MCP

El paquete incluye un segundo ejecutable de consola para usar el servidor MCP por STDIO:

```powershell
.\AGENTE USB MCP.exe
```

Herramientas expuestas:

- `buscar_conocimiento`
- `consultar_documento`
- `listar_documentos`
- `guardar_nota`
- `listar_notas`
- `crear_entidad`
- `crear_relacion`
- `consultar_relaciones`

Las reglas compartidas se cargan desde `config/agent_rules.toml` y se aplican
tanto en la interfaz como en el servidor MCP.

## Privacidad y límites

- El motor se vincula únicamente a `127.0.0.1`.
- No existe telemetría.
- Solo se importan archivos seleccionados expresamente por el usuario.
- Los originales nunca se modifican ni eliminan.
- El texto extraído y las conversaciones se guardan sin cifrado en SQLite.
- El OCR depende de Tesseract y puede cometer errores de reconocimiento.
- Un modelo local pequeño puede ser menos preciso que un servicio en la nube.

Consulte [SECURITY.md](SECURITY.md) para conocer el modelo de seguridad.

## Licencia

Código del proyecto disponible bajo licencia MIT. Los modelos, `llama.cpp`,
Tesseract y las bibliotecas de terceros conservan sus propias licencias.
