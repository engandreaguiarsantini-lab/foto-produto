"""
Microsserviço de tratamento de foto de produto.
Recebe uma imagem, remove o fundo (rembg), aplica uma sombra suave
embaixo do produto, coloca sobre fundo branco e exporta 1080x1080.

Uso:
  POST /processar   (campo de arquivo: "imagem")  -> devolve PNG 1080x1080
  GET  /health      -> {"status": "ok"}
"""

import io
from flask import Flask, request, send_file, jsonify
from rembg import remove
from PIL import Image, ImageFilter

app = Flask(__name__)

# ---- Parâmetros ajustáveis da sombra / canvas ----
TAMANHO = 1080          # lado do canvas final (quadrado)
MARGEM = 0.12           # respiro em volta do produto (12% de cada lado)
SOMBRA_BLUR = 18        # desfoque da sombra (maior = mais suave/espalhada)
SOMBRA_OPACIDADE = 90   # 0-255, intensidade da sombra (90 = suave)
SOMBRA_DESLOC_Y = 22    # quanto a sombra desce em relação ao produto (px)
SOMBRA_ACHATA = 0.18    # achata a sombra verticalmente (efeito "no chão")


def tratar(imagem_bytes: bytes) -> bytes:
    # 1. Remove o fundo -> RGBA com transparência
    sem_fundo = remove(imagem_bytes)
    produto = Image.open(io.BytesIO(sem_fundo)).convert("RGBA")

    # 2. Recorta para a caixa do produto (tira espaço transparente sobrando)
    bbox = produto.getbbox()
    if bbox:
        produto = produto.crop(bbox)

    # 3. Calcula o tamanho do produto dentro do canvas respeitando a margem
    area_util = int(TAMANHO * (1 - 2 * MARGEM))
    prop = min(area_util / produto.width, area_util / produto.height)
    novo_w = max(1, int(produto.width * prop))
    novo_h = max(1, int(produto.height * prop))
    produto = produto.resize((novo_w, novo_h), Image.LANCZOS)

    # 4. Canvas branco final
    canvas = Image.new("RGBA", (TAMANHO, TAMANHO), (255, 255, 255, 255))

    # Posição do produto: centralizado na horizontal, assentado mais pra baixo
    pos_x = (TAMANHO - novo_w) // 2
    pos_y = (TAMANHO - novo_h) // 2

    # 5. Monta a sombra a partir da silhueta (canal alpha do produto)
    alpha = produto.split()[-1]
    sombra = Image.new("RGBA", (TAMANHO, TAMANHO), (0, 0, 0, 0))
    # silhueta cinza-escura usando o alpha do produto como máscara
    silhueta = Image.new("RGBA", produto.size, (0, 0, 0, SOMBRA_OPACIDADE))
    silhueta.putalpha(alpha)
    # achata a silhueta verticalmente para parecer sombra no chão
    silhueta_achatada = silhueta.resize(
        (novo_w, max(1, int(novo_h * SOMBRA_ACHATA)))
    )
    # cola a sombra logo abaixo da base do produto
    sombra_y = pos_y + novo_h - silhueta_achatada.height + SOMBRA_DESLOC_Y
    sombra.paste(silhueta_achatada, (pos_x, sombra_y), silhueta_achatada)
    sombra = sombra.filter(ImageFilter.GaussianBlur(SOMBRA_BLUR))

    # 6. Compõe: branco -> sombra -> produto
    canvas = Image.alpha_composite(canvas, sombra)
    canvas.paste(produto, (pos_x, pos_y), produto)

    # 7. Exporta PNG
    saida = io.BytesIO()
    canvas.convert("RGB").save(saida, format="PNG")
    saida.seek(0)
    return saida.read()


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/processar", methods=["POST"])
def processar():
    if "imagem" not in request.files:
        return jsonify({"erro": "envie o arquivo no campo 'imagem'"}), 400
    arquivo = request.files["imagem"]
    try:
        resultado = tratar(arquivo.read())
    except Exception as e:
        return jsonify({"erro": str(e)}), 500
    return send_file(
        io.BytesIO(resultado),
        mimetype="image/png",
        download_name="produto.png",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
