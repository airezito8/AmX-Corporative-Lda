"""Plugin de exemplo — apaga ou edita livremente."""
from tkinter import messagebox

PLUGIN = {
    "name": "Exemplo Hello",
    "description": "Plugin de demonstração da API. Abre uma janela simples.",
    "version": "1.0",
    "icon": "🔌",
}


def run(ctx):
    app = ctx.get("app")
    messagebox.showinfo(
        "Plugin de exemplo",
        "Olá da app AmX!\n\nEste plugin foi carregado de plugins/exemplo_hello.py.\n"
        "Edita este ficheiro para criar a tua própria ferramenta.",
        parent=app,
    )
    return "Plugin executado."
