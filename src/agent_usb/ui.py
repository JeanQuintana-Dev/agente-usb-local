from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .agent import LocalKnowledgeAgent
from .database import KnowledgeDatabase
from .ingest import SUPPORTED_EXTENSIONS, DocumentImporter
from .model import LlamaClient, ModelManager
from .paths import AppPaths
from .settings import Settings, load_settings


class AgentUsbApp(tk.Tk):
    BACKGROUND = "#F4F7FB"
    NAVY = "#173A63"
    BLUE = "#2D74B8"
    CYAN = "#21A8C7"
    TEXT = "#1C2733"

    def __init__(self, paths: AppPaths):
        super().__init__()
        self.paths = paths
        self.paths.ensure()
        self.settings: Settings = load_settings(paths)
        self.database = KnowledgeDatabase(paths.database)
        self.database.initialize()
        self.importer = DocumentImporter(
            paths,
            self.database,
            max_chunk_characters=self.settings.rules.max_chunk_characters,
        )
        self.model_manager = ModelManager(paths, self.settings)
        self.agent = LocalKnowledgeAgent(
            self.database,
            self.settings,
            LlamaClient(self.model_manager.base_url),
        )
        self.conversation_id: int | None = None
        self.busy = False

        self.title(self.settings.rules.name)
        self.geometry("1100x720")
        self.minsize(850, 580)
        self.configure(bg=self.BACKGROUND)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._configure_styles()
        self._build_ui()
        self._refresh_sidebar()
        self.after(300, self._show_welcome)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Sidebar.TFrame", background=self.NAVY)
        style.configure(
            "Title.TLabel", background=self.NAVY, foreground="white", font=("Segoe UI", 16, "bold")
        )
        style.configure(
            "Sidebar.TLabel", background=self.NAVY, foreground="#DCEAF7", font=("Segoe UI", 9)
        )
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8))
        style.configure(
            "Status.TLabel", background="#E8F1F8", foreground=self.NAVY, padding=(10, 6)
        )

    def _build_ui(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        sidebar = ttk.Frame(self, style="Sidebar.TFrame", width=260)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.columnconfigure(0, weight=1)

        ttk.Label(sidebar, text="AGENTE USB", style="Title.TLabel").grid(
            row=0, column=0, sticky="w", padx=20, pady=(24, 2)
        )
        ttk.Label(sidebar, text="Privado · Local · Sin internet", style="Sidebar.TLabel").grid(
            row=1, column=0, sticky="w", padx=20, pady=(0, 20)
        )

        ttk.Button(
            sidebar,
            text="＋ Nueva conversación",
            command=self._new_conversation,
            style="Primary.TButton",
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=5)
        ttk.Button(
            sidebar,
            text="Importar documentos",
            command=self._choose_documents,
        ).grid(row=3, column=0, sticky="ew", padx=16, pady=5)
        ttk.Button(
            sidebar,
            text="Ver documentos",
            command=self._show_documents,
        ).grid(row=4, column=0, sticky="ew", padx=16, pady=5)
        ttk.Button(
            sidebar,
            text="Iniciar modelo",
            command=self._start_model_async,
        ).grid(row=5, column=0, sticky="ew", padx=16, pady=5)

        ttk.Label(sidebar, text="CONVERSACIONES", style="Sidebar.TLabel").grid(
            row=6, column=0, sticky="w", padx=20, pady=(24, 6)
        )
        self.conversation_list = tk.Listbox(
            sidebar,
            bg=self.NAVY,
            fg="white",
            selectbackground=self.BLUE,
            selectforeground="white",
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 9),
        )
        self.conversation_list.grid(row=7, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.conversation_list.bind("<<ListboxSelect>>", self._select_conversation)
        sidebar.rowconfigure(7, weight=1)

        self.sidebar_info = ttk.Label(sidebar, text="", style="Sidebar.TLabel", justify="left")
        self.sidebar_info.grid(row=8, column=0, sticky="ew", padx=20, pady=(4, 18))

        main = ttk.Frame(self, padding=16)
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Conversación", font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        self.status_label = ttk.Label(header, text="Modelo detenido", style="Status.TLabel")
        self.status_label.grid(row=0, column=1, sticky="e")

        self.chat = ScrolledText(
            main,
            wrap=tk.WORD,
            state=tk.DISABLED,
            bg="white",
            fg=self.TEXT,
            relief=tk.FLAT,
            padx=18,
            pady=18,
            font=("Segoe UI", 10),
        )
        self.chat.grid(row=1, column=0, sticky="nsew")
        self.chat.tag_configure("user", foreground=self.NAVY, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("assistant", foreground=self.BLUE, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("body", spacing3=10)
        self.chat.tag_configure("error", foreground="#B42318")

        composer = ttk.Frame(main)
        composer.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        composer.columnconfigure(0, weight=1)
        self.prompt = tk.Text(
            composer,
            height=4,
            wrap=tk.WORD,
            relief=tk.SOLID,
            borderwidth=1,
            font=("Segoe UI", 10),
        )
        self.prompt.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.prompt.bind("<Control-Return>", lambda _event: self._send())
        self.send_button = ttk.Button(
            composer,
            text="Enviar\nCtrl+Enter",
            command=self._send,
            style="Primary.TButton",
        )
        self.send_button.grid(row=0, column=1, sticky="ns")

    def _show_welcome(self) -> None:
        self._append(
            "Agente",
            "Bienvenido. Importe documentos o escriba una pregunta. "
            "Toda la información se guardará en esta memoria USB.",
            "assistant",
        )

    def _append(self, speaker: str, text: str, tag: str = "body") -> None:
        self.chat.configure(state=tk.NORMAL)
        self.chat.insert(tk.END, f"{speaker}\n", tag)
        self.chat.insert(tk.END, f"{text.strip()}\n\n", "body" if tag != "error" else "error")
        self.chat.configure(state=tk.DISABLED)
        self.chat.see(tk.END)

    def _set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.send_button.configure(state=tk.DISABLED if busy else tk.NORMAL)

    def _new_conversation(self) -> None:
        if self.busy:
            return
        self.conversation_id = None
        self.chat.configure(state=tk.NORMAL)
        self.chat.delete("1.0", tk.END)
        self.chat.configure(state=tk.DISABLED)
        self._show_welcome()
        self.prompt.focus_set()
        self.conversation_list.selection_clear(0, tk.END)

    def _send(self) -> str:
        if self.busy:
            return "break"
        prompt = self.prompt.get("1.0", tk.END).strip()
        if not prompt:
            return "break"
        self.prompt.delete("1.0", tk.END)
        if self.conversation_id is None:
            self.conversation_id = self.agent.new_conversation(prompt)
        self.database.add_message(self.conversation_id, "user", prompt)
        self._append("Tú", prompt, "user")
        self._set_busy(True)
        self._set_status("Procesando…")
        threading.Thread(target=self._answer_worker, args=(prompt,), daemon=True).start()
        return "break"

    def _answer_worker(self, prompt: str) -> None:
        try:
            selected = self.model_manager.start()
            self.after(
                0,
                self._set_status,
                f"{selected.spec.label} · {selected.detected_memory_gb:.1f} GB RAM",
            )
            if self.conversation_id is None:
                raise RuntimeError("No hay una conversación activa.")
            answer = self.agent.answer(self.conversation_id, prompt, persist_user=False)
        except Exception as exc:  # UI boundary: render a safe error instead of crashing.
            self.after(0, self._append, "Error", str(exc), "error")
        else:
            self.after(0, self._append, "Agente", answer.text, "assistant")
        finally:
            self.after(0, self._set_busy, False)
            self.after(0, self._refresh_sidebar)

    def _start_model_async(self) -> None:
        if self.busy:
            return
        self._set_busy(True)
        self._set_status("Iniciando modelo…")

        def worker() -> None:
            try:
                selected = self.model_manager.start()
            except Exception as exc:
                self.after(0, messagebox.showerror, "No se pudo iniciar", str(exc))
                self.after(0, self._set_status, "Modelo detenido")
            else:
                self.after(
                    0,
                    self._set_status,
                    f"{selected.spec.label} · {selected.detected_memory_gb:.1f} GB RAM",
                )
            finally:
                self.after(0, self._set_busy, False)

        threading.Thread(target=worker, daemon=True).start()

    def _choose_documents(self) -> None:
        if self.busy:
            return
        files = filedialog.askopenfilenames(
            title="Seleccionar documentos para importar",
            filetypes=[
                (
                    "Documentos compatibles",
                    " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS)),
                ),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not files:
            return
        self._set_busy(True)
        self._set_status(f"Importando {len(files)} archivo(s)…")
        threading.Thread(target=self._import_worker, args=(files,), daemon=True).start()

    def _import_worker(self, files: tuple[str, ...]) -> None:
        imported = 0
        errors: list[str] = []
        for filename in files:
            try:
                result = self.importer.import_file(Path(filename))
                imported += int(result.created)
            except Exception as exc:
                errors.append(f"{Path(filename).name}: {exc}")

        def finish() -> None:
            self._set_busy(False)
            self._set_status(
                "Modelo activo" if self.model_manager.is_healthy() else "Modelo detenido"
            )
            self._refresh_sidebar()
            message = f"Se importaron {imported} documento(s) nuevos."
            if errors:
                message += "\n\nNo fue posible importar:\n- " + "\n- ".join(errors)
            messagebox.showinfo("Importación finalizada", message)

        self.after(0, finish)

    def _refresh_sidebar(self) -> None:
        conversations = self.database.list_conversations()
        documents = self.database.list_documents()
        self._conversation_ids = [int(item["id"]) for item in conversations]
        self.conversation_list.delete(0, tk.END)
        for item in conversations:
            self.conversation_list.insert(tk.END, item["title"])
        self.sidebar_info.configure(text=f"{len(documents)} documento(s)\nDatos: {self.paths.data}")

    def _select_conversation(self, _event: tk.Event[tk.Misc]) -> None:
        selection = self.conversation_list.curselection()
        if not selection or self.busy:
            return
        self.conversation_id = self._conversation_ids[selection[0]]
        messages = self.database.get_messages(self.conversation_id, limit=200)
        self.chat.configure(state=tk.NORMAL)
        self.chat.delete("1.0", tk.END)
        self.chat.configure(state=tk.DISABLED)
        for message in messages:
            if message["role"] == "user":
                self._append("Tú", message["content"], "user")
            elif message["role"] == "assistant":
                self._append("Agente", message["content"], "assistant")

    def _show_documents(self) -> None:
        documents = self.database.list_documents()
        window = tk.Toplevel(self)
        window.title("Documentos almacenados")
        window.geometry("760x420")
        columns = ("id", "title", "type", "chunks", "date")
        tree = ttk.Treeview(window, columns=columns, show="headings")
        headings = {
            "id": "ID",
            "title": "Documento",
            "type": "Tipo",
            "chunks": "Fragmentos",
            "date": "Importado",
        }
        widths = {"id": 50, "title": 300, "type": 140, "chunks": 80, "date": 160}
        for column in columns:
            tree.heading(column, text=headings[column])
            tree.column(column, width=widths[column], anchor=tk.W)
        for document in documents:
            tree.insert(
                "",
                tk.END,
                values=(
                    document["id"],
                    document["title"],
                    document["mime_type"],
                    document["chunk_count"],
                    document["created_at"],
                ),
            )
        tree.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

    def _close(self) -> None:
        self._set_status("Cerrando…")
        self.model_manager.stop()
        self.destroy()


def run_ui(paths: AppPaths) -> None:
    AgentUsbApp(paths).mainloop()
