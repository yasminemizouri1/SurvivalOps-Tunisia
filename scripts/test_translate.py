import time

from transformers import MarianMTModel, MarianTokenizer

name = "Helsinki-NLP/opus-mt-fr-en"
tokenizer = MarianTokenizer.from_pretrained(name)
model = MarianMTModel.from_pretrained(name)

def translate(text):
    batch = tokenizer([text], return_tensors="pt")
    out = model.generate(**batch, max_new_tokens=64)
    return tokenizer.decode(out[0], skip_special_tokens=True)

translate("test")  # chauffage
for q in ("comment traiter eau avec des gouttes de javel",
          "Comment rendre l'eau potable en situation d'urgence ?",
          "Comment gérer une épidémie de choléra ?"):
    t = time.perf_counter()
    print(q, "->", translate(q), f"({(time.perf_counter() - t) * 1000:.0f} ms)")
