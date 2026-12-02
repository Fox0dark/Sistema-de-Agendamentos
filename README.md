# Sistema de Agendamento (API)

API REST feita em Python com Flask para cadastrar clientes e controlar agendamentos.
O acesso é protegido por login com token JWT e os dados ficam salvos em um banco SQLite.

Projeto desenvolvido para a disciplina do curso de Análise e Desenvolvimento de Sistemas.

## Tecnologias utilizadas

- Python 3
- Flask
- Flask-SQLAlchemy
- SQLite
- python-jose (token JWT)
- Werkzeug (criptografia da senha)
- Pytest (testes automatizados)

## Estrutura do projeto

```
projeto/
├── app.py                 # código principal da API
├── test_agendamentos.py   # testes automatizados
├── agendamentos.db        # banco SQLite (criado automaticamente)
└── README.md
```

## Como executar

1. Clone ou baixe o projeto e entre na pasta:

```bash
cd projeto
```

2. (Opcional) Crie e ative um ambiente virtual:

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / Mac
source venv/bin/activate
```

3. Instale as dependências:

```bash
pip install flask flask-sqlalchemy python-jose pytest
```

4. Rode a aplicação:

```bash
python app.py
```

A API vai ficar disponível em `http://127.0.0.1:5000`.
O banco de dados e as tabelas são criados automaticamente na primeira execução.

## Como funciona a autenticação

1. O usuário se cadastra na rota `/usuarios/registro`.
2. Depois faz login em `/usuarios/login` e recebe um **token**.
3. Nas demais rotas, o token deve ser enviado no cabeçalho da requisição:

```
Authorization: Bearer SEU_TOKEN_AQUI
```

O token vale por **2 horas**. Depois disso é preciso fazer login novamente.

## Rotas da API

| Método | Rota                  | Descrição                         | Precisa de token |
|--------|-----------------------|-----------------------------------|------------------|
| GET    | `/`                   | Verifica se o sistema está no ar  | Não              |
| POST   | `/usuarios/registro`  | Cadastra um novo usuário          | Não              |
| POST   | `/usuarios/login`     | Faz login e retorna o token       | Não              |
| POST   | `/clientes`           | Cadastra um cliente               | Sim              |
| GET    | `/clientes`           | Lista todos os clientes           | Sim              |
| GET    | `/clientes/<id>`      | Mostra um cliente pelo id         | Sim              |
| DELETE | `/clientes/<id>`      | Exclui um cliente                 | Sim              |
| POST   | `/agendamentos`       | Cria um agendamento               | Sim              |
| GET    | `/agendamentos`       | Lista todos os agendamentos       | Sim              |
| DELETE | `/agendamentos/<id>`  | Cancela um agendamento            | Sim              |

## Exemplos de uso

### Cadastrar usuário

`POST /usuarios/registro`

```json
{
  "nome": "Maria Silva",
  "email": "maria@email.com",
  "senha": "123456"
}
```

Resposta (201):

```json
{ "mensagem": "Usuario cadastrado!" }
```

### Fazer login

`POST /usuarios/login`

```json
{
  "email": "maria@email.com",
  "senha": "123456"
}
```

Resposta (200):

```json
{
  "mensagem": "Login realizado!",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

### Cadastrar cliente

`POST /clientes`

```json
{
  "nome": "João Souza",
  "telefone": "66999990000",
  "email": "joao@email.com"
}
```

Resposta (201):

```json
{ "mensagem": "Cliente cadastrado!", "id": 1 }
```

> Nome e telefone são obrigatórios. O email é opcional.

### Criar agendamento

`POST /agendamentos`

```json
{
  "cliente_id": 1,
  "data_hora": "2030-05-20T14:00:00",
  "descricao": "Consulta de rotina"
}
```

Resposta (201):

```json
{ "mensagem": "Agendamento criado!", "id": 1 }
```

> A data deve seguir o formato `AAAA-MM-DDTHH:MM:SS`.
> A descrição é opcional.

### Cancelar agendamento

`DELETE /agendamentos/1`

Resposta (200):

```json
{ "mensagem": "Agendamento cancelado!" }
```

O agendamento não é apagado do banco, apenas muda o status para `Cancelado`.

## Regras de negócio

- Não é possível cadastrar dois agendamentos ativos no mesmo horário.
- Um agendamento só pode ser criado para um cliente que já existe.
- Um cliente que possui agendamentos não pode ser excluído.
- Agendamentos cancelados liberam o horário para um novo agendamento.
- As senhas são salvas criptografadas no banco.

## Códigos de resposta

| Código | Significado                                              |
|--------|----------------------------------------------------------|
| 200    | Requisição realizada com sucesso                         |
| 201    | Registro criado com sucesso                              |
| 400    | Dados faltando ou inválidos                              |
| 401    | Token não informado, inválido ou login incorreto         |
| 404    | Cliente ou agendamento não encontrado                    |
| 409    | Conflito (email repetido, horário ocupado, etc.)         |
| 500    | Erro interno do servidor                                 |

Os erros são devolvidos neste formato:

```json
{ "erro": "Horario ja ocupado", "codigo": 409 }
```

## Banco de dados

Foram criadas 3 tabelas:

- **Usuario**: id, nome, email, senha
- **Cliente**: id, nome, telefone, email
- **Agendamento**: id, data_hora, descricao, status, cliente_id (chave estrangeira para Cliente)

## Testes automatizados

Para rodar os testes:

```bash
pytest
```

Os testes verificam:

- cadastro de agendamento com sucesso
- bloqueio de horário já ocupado
- rejeição de cliente inexistente
- rejeição de data inválida
- cancelamento de agendamento
- bloqueio de acesso sem token

Cada teste cria seus próprios dados e remove tudo no final, para não alterar os dados reais do banco.
