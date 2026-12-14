"""
Cada módulo deste pacote responde uma pergunta de negócio e expõe:
    TITULO       texto do título da seção
    ANCORA       id usado no menu lateral
    renderizar() desenha resposta, gráfico e tabela
"""

from perguntas import (p1_orgaos, p2_destinos, p3_maior_duracao,
                       p4_tipo_pagamento, p5_meio_transporte, p6_uf_destino,
                       p7_orgao_pagador)

# Ordem em que as perguntas aparecem no dashboard
PERGUNTAS = [
    p1_orgaos,
    p2_destinos,
    p3_maior_duracao,
    p4_tipo_pagamento,
    p5_meio_transporte,
    p6_uf_destino,
    p7_orgao_pagador,
]
