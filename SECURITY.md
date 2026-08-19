# Seguridad

## Modelo de funcionamiento

Agente USB Local está diseñado para ejecutar todo el procesamiento en el equipo
del usuario. El proceso de inferencia se enlaza únicamente a `127.0.0.1` y no
requiere servicios remotos durante el uso normal.

## Decisiones deliberadas

- Los datos se almacenan sin cifrado por requerimiento del proyecto.
- No se almacenan claves API, credenciales ni tokens.
- No hay telemetría ni actualización automática.
- Los archivos externos se leen solo después de una selección explícita.
- Al importar, se crea una copia dentro de la memoria y no se modifica el original.
- El servidor MCP valida rutas y limita las operaciones al directorio de la USB.
- Las herramientas que escriben información se describen como operaciones de escritura.

## Riesgos conocidos

1. La pérdida o robo de la memoria expone su contenido.
2. Un equipo infectado puede modificar o copiar archivos de cualquier USB conectada.
3. Los documentos pueden contener instrucciones maliciosas; se tratan como datos y
   nunca deben reemplazar las reglas del agente.
4. Un modelo local puede producir respuestas incorrectas. Las respuestas deben incluir
   fuentes cuando provengan de documentos.
5. No se puede garantizar ejecución automática al insertar la memoria en Windows.

## Recomendaciones

- Mantenga una copia de seguridad desconectada.
- Expulse la memoria de forma segura para evitar corrupción de SQLite.
- Verifique los hashes de binarios y modelos durante la preparación.
- Use únicamente modelos y runtimes obtenidos de fuentes oficiales.
- No conecte la memoria a equipos que no sean de confianza.

## Reporte de vulnerabilidades

Abra un aviso privado de seguridad en GitHub. No publique datos reales, documentos
confidenciales ni rutas que contengan información personal.
