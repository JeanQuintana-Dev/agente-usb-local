# Componentes de terceros

Este repositorio no redistribuye modelos GGUF ni binarios de inferencia. El script
de preparación permite obtenerlos desde sus proyectos oficiales.

| Componente | Finalidad | Proyecto | Licencia del proyecto |
|---|---|---|---|
| llama.cpp | Inferencia local | https://github.com/ggml-org/llama.cpp | MIT |
| Qwen3 GGUF | Modelos de lenguaje | https://huggingface.co/Qwen | Apache-2.0 en los modelos seleccionados |
| Tesseract | OCR local | https://github.com/tesseract-ocr/tesseract | Apache-2.0 |
| MCP Python SDK | Servidor MCP | https://github.com/modelcontextprotocol/python-sdk | MIT |

Las dependencias Python se declaran en `pyproject.toml`. Antes de distribuir una
compilación, revise las licencias incluidas por PyInstaller y las condiciones del
modelo exacto que se haya instalado en la memoria.
