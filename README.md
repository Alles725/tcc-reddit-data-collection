# Coleta e consolidação de mensagens do Reddit

Código utilizado no Trabalho de Conclusão de Curso **O Impacto das LLMs na Experiência do Desenvolvedor Iniciante**. Os dois scripts foram preservados na versão utilizada para a coleta em lote das 37 threads.

## Arquivos

- `baixar_reddit_em_lote.js`: coleta os dados disponibilizados pelo Reddit para as threads informadas e exporta um JSON em lote, sem nomes de usuário ou IDs de perfis nos metadados.
- `consolidar_reddit.py`: processa os arquivos JSON e gera um CSV consolidado, uma árvore JSON por thread e um resumo da coleta.

## Requisitos

- Navegador com suporte a JavaScript e ferramentas de desenvolvedor.
- Python 3.10 ou superior. Não são necessárias bibliotecas externas.
- Acesso autorizado aos dados do Reddit, conforme as regras da plataforma aplicáveis à finalidade da coleta.

## Execução

Para reproduzir a etapa de consolidação a partir de arquivos JSON obtidos de forma autorizada, execute na pasta do projeto:

```bash
python3 consolidar_reddit.py reddit_lote_anonimo*.json
```

O coletor JavaScript original foi executado no console de uma aba do Reddit, com a sessão do navegador ativa. Sua interface recebe uma URL de thread por linha e exporta um arquivo `reddit_lote_anonimo_<data>.json`. Consulte o código antes de executá-lo. O acesso depende das permissões e restrições vigentes da plataforma; o script registra falhas HTTP e interrompe o lote quando recebe HTTP 429.

Também é possível consolidar arquivos JSON individuais compatíveis com o formato do script:

```bash
python3 consolidar_reddit.py thread_*.json
```

## Saída

Na pasta `resultado_reddit/` são gerados:

- `todas_mensagens.csv`: uma linha por post, comentário ou resposta;
- `thread_<id>.json`: estrutura hierárquica de cada discussão;
- `resumo_coleta.json`: contagens e indicadores de possível incompletude.

| Campo | Descrição |
|---|---|
| `thread_id` | Identificador original da thread (`t3_...`). |
| `mensagem_id` | Identificador original da mensagem (`t3_...` ou `t1_...`). |
| `responde_a` | Identificador da mensagem à qual o registro responde. |
| `nivel` | Profundidade na hierarquia da discussão. |
| `tipo` | Post, comentário ou resposta. |
| `op` | `true` para o autor original, `false` para outro autor e vazio quando indeterminado. |
| `titulo` | Título do post. |
| `texto` | Conteúdo textual da mensagem. |

## Limitações e privacidade

Os scripts preservam os identificadores originais para rastreabilidade. A coleta depende dos dados entregues pela plataforma e pode não incluir mensagens removidas ou comentários não expandidos. A ausência de identificação do autor pode impedir a classificação automática do OP. Os textos podem conter menções a usuários, mesmo quando nomes de usuário não são armazenados como metadados.

Este repositório contém apenas o código e sua documentação. Não inclui o corpus, arquivos de coleta, credenciais ou resultados da codificação qualitativa. As etapas posteriores de limpeza, revisão manual e seleção de relevância não são executadas automaticamente por estes dois scripts.
