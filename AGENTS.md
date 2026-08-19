# Reglas para agentes de desarrollo

- Mantener el funcionamiento completamente offline durante la ejecución.
- No agregar telemetría, analítica, actualizaciones automáticas ni llamadas externas.
- Toda ruta de datos debe resolverse dentro de `AGENT_USB_HOME`.
- No leer archivos fuera de la memoria salvo selección expresa durante una importación.
- No guardar secretos, tokens o claves API.
- Preservar los archivos originales; las importaciones trabajan sobre copias.
- Las acciones destructivas requieren confirmación explícita en la interfaz.
- Toda respuesta basada en documentos debe conservar referencias de fuente.
- Mantener compatibilidad con Windows 10/11 x64 y Python 3.11.
- Ejecutar `pytest` y `ruff check .` antes de publicar cambios.
