# APM — Agent Package Manager

Gerenciador de pacotes para skills e tasks de agentes de IA.
Registry: https://github.com/Matosoe/apm_aws_athena

## Instalação

```bash
py -m pip install -e /c/Projetos/apm-cli
```

O comando `apm` fica disponível via `py -m apm`.

## Comandos

```bash
# Buscar pacotes no registry
py -m apm search "athena orders"

# Instalar um pacote
py -m apm install aws-athena-mcp
py -m apm install aws-athena-mcp@1.0.0

# Listar pacotes instalados
py -m apm list

# Ver detalhes de um pacote
py -m apm info aws-athena-mcp

# Criar um novo pacote do zero
py -m apm init ./meu-pacote --name meu-pacote --author "Seu Nome"

# Validar antes de publicar
py -m apm validate ./meu-pacote

# Publicar no registry GitHub
py -m apm publish ./meu-pacote --token ghp_...
# ou: export APM_GITHUB_TOKEN=ghp_... && py -m apm publish ./meu-pacote

# Migrar do aws-athena-mcp (Fase 5)
py -m apm migrate /c/Projetos/aws-athena-mcp --output ./meu-pacote --name aws-athena-mcp

# Para skills no S3 exportadas localmente:
py -m apm migrate /c/Projetos/aws-athena-mcp --skills-dir ./skills-export --output ./meu-pacote

# Remover pacote
py -m apm uninstall aws-athena-mcp

# Iniciar o MCP server genérico
py -m apm mcp-serve
```

## Formato do pacote

```
meu-pacote/
  package.yaml          ← manifesto obrigatório
  skills/
    *.md                ← skills com YAML frontmatter
  tasks/
    *.yaml              ← tasks (sequências de chamadas MCP)
```

### package.yaml

```yaml
name: aws-athena-orders
version: 1.0.0
description: "Skills e tasks para análise de pedidos no Athena"
author: "Seu Nome"
tags: [athena, orders, analytics]
min_apm_version: "0.1.0"
dependencies: []
skills:
  - skills/orders_daily.md
tasks:
  - tasks/daily_refresh.yaml
aws_context:
  region: us-east-1
  databases: [analytics]
```

### Skill (.md com frontmatter)

```markdown
---
skill_id: analytics.orders_daily
title: "Análise diária de pedidos"
summary: "Queries para volume e receita diária."
description: "Contexto estendido para o agente."
database_name: analytics
table_name: orders
tags: [orders, daily, revenue]
apm_package: aws-athena-orders
apm_version: "1.0.0"
---

# Análise diária de pedidos

Conteúdo markdown...
```

### Task (.yaml)

```yaml
id: daily_refresh
name: "Refresh diário do catálogo"
version: "1.0.0"
description: "Atualiza o catálogo todo dia."
tags: [daily, catalog]
stop_on_failure: false
steps:
  - tool: refresh_catalog_index
    arguments: {}
```

## MCP Server genérico (Fase 4)

Configure no `mcp.json` do VS Code (ou Copilot):

```json
{
  "servers": {
    "apm": {
      "command": "py",
      "args": ["-m", "apm", "mcp-serve"]
    }
  }
}
```

### Tools disponíveis:
- `apm_search_skills` — busca skills por texto
- `apm_get_skill` — conteúdo completo de uma skill
- `apm_list_skills` — lista todas as skills instaladas
- `apm_list_tasks` — lista todas as tasks instaladas
- `apm_get_task` — definição completa de uma task
- `apm_list_packages` — lista pacotes instalados
- `apm_route_request` — roteamento: skill vs task para um pedido

## Registry GitHub

O registry usa o repo `Matosoe/apm_aws_athena` com a seguinte estrutura:

```
packages/
  {name}/
    {version}/
      package.yaml
      skills/
      tasks/
registry.jsonl    ← índice global (gerado automaticamente pelo apm publish)
```

Para publicar, crie um GitHub PAT com permissão `repo:write` e defina:

```bash
export APM_GITHUB_TOKEN=ghp_...
py -m apm publish ./meu-pacote
```

## Migrar skills do S3

As skills do aws-athena-mcp ficam no S3. Para migrar:

1. Exporte as skills para um diretório local:
   ```bash
   aws s3 sync s3://seu-bucket/mcp/athena/skills/ ./skills-export/
   ```
2. Execute a migração:
   ```bash
   py -m apm migrate /c/Projetos/aws-athena-mcp \
     --skills-dir ./skills-export \
     --output ./apm-athena-package \
     --name aws-athena-mcp
   ```
3. Valide e publique:
   ```bash
   py -m apm validate ./apm-athena-package
   py -m apm publish ./apm-athena-package
   ```
