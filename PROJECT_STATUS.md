# PROJECT_STATUS

Etapa atual: Farmacobusque v1.0.0 com verificador manual de atualizações (GitHub Releases), novo README.md e pacotes RELEASE/ atualizados.
Concluídas: Etapas 1–12 + ficha clínica + verificador manual GitHub (`version.py`/`updater.py`) + README.md completo + pacotes RELEASE/ + auditoria de privacidade.
Pendências: subir commit para o GitHub, anexar pacotes de RELEASE/ na Release v1.0.0 e disparar o workflow build-windows.yml.
Observações:
- Auditoria de privacidade/segurança: 0 caminhos locais, 0 segredos/chaves e 0 dados pessoais nos arquivos versionados.
- RELEASE/ atualizado: Linux ZIP (175,4 MiB), Linux AppImage (125,5 MiB) e kit Windows (72,1 MiB) — todos validados offline.
- Verificador de atualizações é 100% manual (aba Configurações), usa apenas stdlib (`urllib.request`, timeout 8s) e preserva dados pessoais.
- Testes: '.venv/bin/python -m pytest -v' → 57 passed (100% offline).
