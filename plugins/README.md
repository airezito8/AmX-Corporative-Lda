# Plugins — AmX Corporative Lda

Coloca aqui ficheiros `.py`. Cada plugin deve definir um dicionário `PLUGIN`
e uma função `run(ctx)`:

```python
PLUGIN = {
    "name": "O meu plugin",
    "description": "Descrição curta",
    "version": "1.0",
    "icon": "🔌",
}

def run(ctx):
    app = ctx["app"]
    return "Olá!"
```

O plugin é carregado quando abres a página **Ferramentas**. Erros de
importação ou de contrato aparecem na descrição da secção e não impedem a app
de arrancar.
