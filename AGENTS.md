# Handoff para as próximas IAs

## Prioridade imediata

1. Validar o publicador direto da App Store e a interface desktop:
   - Já passaram 17 testes direcionados de App Store, publicador e Firebase.
   - `compileall` e `git diff --check` passaram.
   - Os testes do desktop ainda não foram executados: o ambiente atual não tem `cryptography`, necessário ao importar a interface.
   - Segue a gestão de dependências já usada pelo projeto; não instales pacotes Python globalmente.
2. Executar a suíte completa e os testes do desktop num ambiente com as dependências do projeto. Corrige apenas regressões relacionadas com esta tarefa.
3. Se a interface passar, orientar o utilizador a fazer uma publicação manual de teste no seu próprio computador. Não recolhas nem peças que envie o token GitHub.

## Estado da App Store

- A descoberta dinâmica e instalação de aplicações publicadas já estão implementadas.
- O publicador desktop valida um ZIP `apps/<id>/...` e escreve diretamente na API do GitHub.
- O desktop pede um token GitHub mascarado em cada publicação; o token é usado em memória e não deve ser guardado pela aplicação.
- O token deve ter acesso apenas a `JeronymusAnonymus/ca-os-appstore`, com `Contents: Read and write`.
- `admin_email.txt` controla a visibilidade do botão para a conta Firebase correspondente. O email não autoriza escritas no GitHub; o token é a credencial de escrita.
- O guia do utilizador está na secção da App Store do `README.md`.

## Limites obrigatórios

- O utilizador não quer gastar dinheiro. Não atives o plano Firebase Blaze, não cries serviços pagos e não faças deploy de Firebase Functions.
- O publicador não deve depender de GitHub CLI nem de um backend alojado.
- Nunca peças, registes, testes ou coloques o token do utilizador em ficheiros, Firebase, logs, argumentos de comandos ou mensagens. Não tentes publicar sem autorização expressa do utilizador.
- `firebase.json` e `functions/` ainda contêm o rascunho anterior de Firebase Functions. Não são usados pelo publicador atual; não os deployes. Não os apagues sem autorização explícita.
- Preserva alterações preexistentes e não relacionadas no worktree.
