import os, json

SRC = "/c/Users/Art_Dpc/Desktop/Python".replace("/c/", "C:/")
OUT = "embedded_block.txt"

scripts = {}
for root, dirs, files in os.walk(SRC):
    for f in files:
        if f.endswith(".py"):
            full = os.path.join(root, f)
            rel = os.path.relpath(full, SRC)
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as fh:
                    scripts[rel] = fh.read()
            except Exception as e:
                scripts[rel] = f"# ERROR reading: {e}"

# Build a Python dict literal
lines = ["EMBEDDED_SCRIPTS = {"]
for k, v in scripts.items():
    # use repr for safe string
    lines.append(f"    {k!r}: {v!r},")
lines.append("}")

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))

print("scripts:", len(scripts))
print("written:", OUT)
