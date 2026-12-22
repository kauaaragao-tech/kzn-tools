# KZN Tools

Baixa vídeos, áudios e imagens a partir do link. Ferramenta interna do KZN Studio.

## Instalar

**Mac:** abra o Terminal, cole e aperte Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/kauaaragao-tech/kzn-tools/main/instalar.sh | bash
```

**Windows:** abra o PowerShell, cole e aperte Enter:

```powershell
irm https://raw.githubusercontent.com/kauaaragao-tech/kzn-tools/main/instalar.ps1 | iex
```

Dúvidas de uso e login do Instagram: [LEIA-ME.txt](LEIA-ME.txt).

## Publicar uma versão

1. Altere o que está em `app/`.
2. Aumente o número em `app/version.json`. Sem isso, ninguém recebe a mudança.
3. Espere os testes de Mac e Windows passarem e junte na `main`.

Cada pessoa recebe a versão nova ao abrir o app. Se ela não abrir, o app volta sozinho para a anterior.
Mudanças em `boot.py` e nos instaladores só chegam para quem instalar de novo.

Quem pode gravar na `main` altera o app no computador de todo o time. Libere esse acesso só para quem precisa.

Baixe só conteúdo próprio, do cliente ou com autorização de uso.
