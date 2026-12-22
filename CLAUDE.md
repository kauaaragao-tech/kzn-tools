# KZN Tools

Hub de ferramentas do KZN Studio para Mac e Windows, usado pelo time. Hoje só "Baixar por link" funciona (YouTube, Instagram, Pinterest); as outras peças do hub estão marcadas como `soon`. Textos da interface, comentários e commits em português.

## Regras

- **A `main` é produção.** O app instalado se atualiza por ela. Trabalhe em uma branch separada, mostre funcionando e só envie para a `main` com o ok do Kauã.
- **Toda mudança que deve chegar no time precisa subir `app/version.json`.** Sem isso ninguém recebe. Use só números e pontos (`1.4.0`): `boot.py` converte cada parte em `int`, e algo como `1.4.0-beta` quebra a atualização.
- **`boot.py` e instaladores só chegam a quem reinstalar.** A atualização troca apenas a pasta `app/`. Como `server.py` importa o `boot.py` instalado (`boot().newer()`), o código novo em `app/` precisa funcionar com o `boot.py` antigo.
- **Identidade:** preto, branco e vermelho `#e4111d`, fonte Poppins. Use as variáveis de `:root` em `app/web/app.css` (`--black`, `--red`, `--deep`...), sem cores novas.
- Toda mudança precisa servir para Mac e Windows (`MAC` / `WIN` em `server.py`).

## Mapa

| Arquivo | Papel |
|---|---|
| `boot.py` | Ponto de entrada: busca versão nova na `main`, troca `app/`, abre `server.py` e volta para a anterior se ele cair |
| `app/server.py` | Todo o backend: servidor HTTP local, análise de links, downloads, conversão, janela nativa |
| `app/web/hub.js` | Lista `TOOLS`, animações e troca de tela (`go`) |
| `app/web/app.js` | Tela "Baixar por link", ajustes e aviso de versão nova |
| `app/web/index.html`, `app.css` | Marcação e estilo, sem framework nem etapa de build |
| `app/requirements.txt` | Motores, sem versão fixa: yt-dlp, gallery-dl, deno, ffmpeg, pillow, pywebview |
| `.github/workflows/testar.yml` | Instala e abre o app em Mac (Apple e Intel) e Windows, em PRs e na `main`. Não testa downloads |

Instalação: `~/Library/Application Support/KZN Tools` no Mac, `%LOCALAPPDATA%\KZN Tools` no Windows. Lá ficam `venv/`, `bin/`, `config.json`, `app/`, `app.anterior/` e os logs (`kzn-tools.log`; no Windows também `boot.log`).

## Rodar em desenvolvimento

Não rode o instalador para testar: ele fecha e substitui o app em uso. Também não basta rodar `server.py`: se achar um KZN Tools aberto nas portas 47615 a 47624, ele só traz aquela janela para a frente e sai.

No Mac, com o app já instalado, isto sobe o código do repositório na porta 47700, com ajustes e downloads separados. Rode na raiz do repositório:

```bash
export KZN_DATA="$(mktemp -d)" PYTHONDONTWRITEBYTECODE=1
K="$HOME/Library/Application Support/KZN Tools"
ln -s "$K/venv" "$KZN_DATA/venv"; cp boot.py "$KZN_DATA/"; date +%s > "$KZN_DATA/.atualizado"
echo "{\"folder\": \"$KZN_DATA/baixados\"}" > "$KZN_DATA/config.json"
"$K/venv/bin/python" -c 'import sys; sys.path.insert(0, "app"); import server; server.PORTS = range(47700, 47701); sys.argv = ["server.py", "--no-open"]; server.main()'
```

Abra `http://127.0.0.1:47700/`. O `.atualizado` recente evita que o teste atualize os motores do `venv` instalado, que é compartilhado. HTML, CSS e JS mudam ao recarregar (CSS e JS têm cache de 10 minutos: use Cmd+Shift+R); `server.py` exige reiniciar. Com `--no-open`, a janela nativa e o Dock não são testados.

## Como funciona

- **Atualização do app:** ao abrir, `boot.py` compara as versões e baixa o zip da `main`. Se `server.py` cair nos primeiros 8 segundos, restaura `app.anterior` e grava a versão em `.versao-com-erro`, que não é mais tentada: a correção precisa de outro número. Erro que aparece depois disso não é desfeito.
- **Não guarde dados do usuário em `app/`:** a pasta inteira é trocada. Use `ROOT`.
- **Motores:** atualizados a cada 3 dias ou em "Buscar atualizações". Como não têm versão fixa, um download pode parar ou voltar a funcionar sem mudança no código. Se `requirements.txt` mudar, são reinstalados na abertura.
- **Fluxo:** `POST /api/analyze` guarda o resultado em `entries` e devolve as opções; `POST /api/download` cria um job (até 3 ao mesmo tempo); a tela consulta `GET /api/jobs`.
- **Segurança:** só `127.0.0.1`, com checagem de `Host`; todo POST exige o cabeçalho `X-KZN` com o token inserido no `index.html`. Mantenha isso em rotas novas.
- **Arquivos web:** o servidor só entrega o que está direto em `app/web/`, sem subpastas.
- **Escolha do motor** (`analyze`): YouTube usa yt-dlp; reel tenta yt-dlp e depois gallery-dl; post do Instagram e Pinterest, o contrário.
- **Login:** cookies do navegador escolhido em Ajustes. No Instagram são usados sempre que há navegador escolhido; nos outros sites, só se a tentativa sem login falhar.
- **Vídeo final:** sempre MP4. Com `compat` ligado, o que não for H.264 é convertido (`h264_videotoolbox` no Mac, com `libx264` de reserva).
- **Erros:** levante `Friendly("mensagem", "settings")`; o segundo argumento mostra o botão "Abrir ajustes". `friendly()` traduz os erros dos motores.

## Nova ferramenta no hub

1. Em `TOOLS` (`hub.js`), troque `soon: true` por `view: 'id'`.
2. Crie `<section id="id" hidden>` no `index.html`, com um botão `data-act="hub"` para voltar.
3. Confira o visual: toda peça com `view` recebe hoje o ícone de download, o destaque `.main` e `id="tileText"`, pensados para uma única ferramenta ativa. A segunda exige ajustar esse trecho.

## Testar antes de enviar

O CI não baixa nada, então teste downloads reais e confira se o arquivo abre. Use só conteúdo próprio, do cliente ou autorizado.

Verificado em 22/12/2026 no Mac, versão 1.3.0, yt-dlp 2026.12.12, sem login:

- YouTube `watch?v=SkVqJ1SGeL0` (Blender, licença aberta): MP4 1080p H.264 e MP3 320 kbps, ok.
- Instagram `/nasa/reel/Dg0iHhQK_Q9/`: MP4 720 × 1280 H.264, ok.
- Instagram `/p/DhQo1NFjCwr/` (foto): 401, e o app pede login como esperado. Download com login não testado.
