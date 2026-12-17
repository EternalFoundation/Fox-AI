# 🦊 Raposa IA

O **Raposa IA** é um mascote em pixel art que mora na sua área de trabalho e conversa com você usando inteligência artificial — por texto ou por voz. Você pode escolher o personagem, dar um nome (como a **Yuki**), definir a personalidade e deixar ela ali no cantinho da tela enquanto você trabalha ou estuda.

<img width="188" height="264" alt="image" src="https://github.com/user-attachments/assets/a2c01b11-24e2-487d-9df3-332e6c3e20ee" />


## Como instalar (Debian / Ubuntu e derivados)

Primeiro, baixe o arquivo `.deb` mais recente lá na aba de **Releases**: `https://github.com/[SEU-USUARIO]/[SEU-REPOSITORIO]/releases`

Depois, é só instalar de um destes jeitos:

- **Pela loja do sistema:** se você usa uma loja gráfica com suporte a `apt`, dê um duplo clique no arquivo `.deb` e clique em instalar.
- **Pelo terminal:** abra o terminal na pasta onde o arquivo foi baixado e rode:

```bash
sudo apt install ./raposa-ia_1.5.5_all.deb
```

## Primeiros passos

Assim que você abrir o Raposa IA pela primeira vez, vai passar por um setup rapidinho de dois passos.

### 1. Sua API key



Escolha a IA que quer usar (por exemplo, **Google Gemini**) e cole a sua API key. Se ainda não tiver uma, é só clicar em **"Não tenho uma key: criar uma"**. Marque **"Mostrar a key"** se quiser conferir o que colou.

Sua API Key é armazenada localmente no seu computador e utilizada para autenticar as solicitações ao provedor de IA selecionado.

Depois, clique em **Confirmar**.



### 2. Escolhendo o modelo

Com a chave validada, o app mostra os modelos de chat disponíveis pra ela (como o `Gemini 3.1 Flash Lite`). Escolha o que preferir e clique em **Confirmar**.



## Deixando o mascote do seu jeito

Pronto o setup, é só configurar o seu mascote na tela de **Configurações**. Lá dá pra:

- trocar de modelo ou mexer na IA e nas API keys;
- clicar em **Escolher mascote** para mudar o personagem;
- abrir **Meus chats** e a **Memória** do mascote;
- mudar o **Nome do mascote** e escrever a **Personalidade** que quiser;
- ajustar o **Tamanho do mascote** pelo controle deslizante;
- decidir se ele deve **ficar por cima das outras janelas** e **iniciar junto com o sistema**.

Quando terminar, clique em **Salvar** e em **Mostrar mascote**. Se quiser fechar o programa de vez, é só usar **Sair do app completamente**.



## Como conversar

Quando o mascote aparecer na tela, vão aparecer 3 botões bem embaixo dele:

1. **Primeiro botão (quadrado com lápis):** abre o chat pra conversar por texto.
2. **Segundo botão (ondas de voz):** pra falar por voz.
3. **Terceiro botão (setas de expandir):** abre o **Chat Mode**.

<img width="233" height="292" alt="image" src="https://github.com/user-attachments/assets/838b3d9b-215c-42d8-8844-77aaaf138f0d" />



### Chat Mode

No **Chat Mode**, a conversa ganha uma tela própria, com cara de diálogo de jogo. Dá pra digitar na barra lá embaixo, usar o botão `+`, mandar áudio ou navegar pelas suas conversas antigas na barra lateral **CONVERSAS** — além de criar uma **+ Nova conversa**, abrir as **Configurações** ou clicar em **Voltar pro desktop**.

<img width="1285" height="784" alt="image" src="https://github.com/user-attachments/assets/14c83962-ba0e-4c27-873a-da560e79c109" />


## Licença

Esse projeto usa a **GNU GPL v2.0**.

Na prática, isso significa que você pode usar o app, olhar o código, modificar o que quiser e compartilhar sua versão com outras pessoas — desde que continue distribuindo sob a mesma licença (GPL v2.0) e mantenha os créditos originais. O software é disponibilizado como está, sem garantias.

## Como usar com FreeLLMAPI

O **Raposa IA** também funciona direto com o **FreeLLMAPI**. O processo continua em 2 passos:

1. Na tela **Vamos começar**, escolha **FreeLLMAPI** no seletor de IA e preencha os campos:
   - **Endereço do FreeLLMAPI:** `SEU ENDEREÇO AQUI`
   - **API key:** cole a sua chave (marque **Mostrar a key** se quiser conferir, ou clique em **"Não tenho uma key: criar uma"** se ainda não tiver uma)

   Depois, clique em **Confirmar**.

2. Com tudo validado, escolha um dos modelos de chat disponíveis e clique em **Confirmar**. Pronto, é só aproveitar o mascote!

[images/setup-freellmapi.png]

Você pode ler o texto completo da licença aqui: [GNU General Public License v2.0]



