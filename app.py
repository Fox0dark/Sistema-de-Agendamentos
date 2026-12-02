from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from functools import wraps

# ---------------------------------------------------------
# CONFIGURACAO DO APLICATIVO
# ---------------------------------------------------------
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///agendamentos.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = "chave-secreta-agendamento-2026"

db = SQLAlchemy(app)

# ---------------------------------------------------------
# MODELOS (TABELAS DO BANCO)
# ---------------------------------------------------------
class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    senha = db.Column(db.String(255), nullable=False)


class Cliente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120))


class Agendamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, nullable=False)
    descricao = db.Column(db.String(200))
    status = db.Column(db.String(30), default="Agendado")
    cliente_id = db.Column(db.Integer, db.ForeignKey("cliente.id"), nullable=False)


# cria as tabelas no banco caso ainda nao existam
with app.app_context():
    db.create_all()

# ---------------------------------------------------------
# TRATAMENTO DE ERROS
# ---------------------------------------------------------
@app.errorhandler(HTTPException)
def tratar_erro_http(erro):
    ### erros conhecidos do HTTP (404, 405, etc.)
    resposta = {"erro": erro.description, "codigo": erro.code}
    return jsonify(resposta), erro.code


@app.errorhandler(Exception)
def tratar_erro_interno(erro):
    ### qualquer outro erro que nao foi previsto
    db.session.rollback()
    app.logger.exception("Erro inesperado na aplicacao")
    resposta = {"erro": "Erro interno do servidor", "codigo": 500}
    return jsonify(resposta), 500

# ---------------------------------------------------------
# AUTENTICACAO
# ---------------------------------------------------------
@app.route("/usuarios/registro", methods=["POST"])
def registrar_usuario():
    dados = request.get_json(silent=True)
    if dados is None:
        dados = {}

    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")

    ### verifica se todos os campos foram preenchidos
    if not nome or not email or not senha:
        return jsonify({"erro": "Preencha todos os campos", "codigo": 400}), 400

    ### verifica se o email ja existe no banco
    usuario_existente = Usuario.query.filter_by(email=email).first()
    if usuario_existente:
        return jsonify({"erro": "Email ja cadastrado", "codigo": 409}), 409

   ## # salva a senha criptografada (nunca em texto puro)
    senha_criptografada = generate_password_hash(senha)

    novo_usuario = Usuario(nome=nome, email=email, senha=senha_criptografada)
    db.session.add(novo_usuario)
    db.session.commit()

    return jsonify({"mensagem": "Usuario cadastrado!"}), 201


@app.route("/usuarios/login", methods=["POST"])
def login():
    dados = request.get_json(silent=True)
    if dados is None:
        dados = {}

    email = dados.get("email")
    senha = dados.get("senha")

    if not email or not senha:
        return jsonify({"erro": "Informe email e senha", "codigo": 400}), 400

    usuario = Usuario.query.filter_by(email=email).first()

    ### se nao achou o usuario ou a senha esta errada
    if usuario is None or not check_password_hash(usuario.senha, str(senha)):
        return jsonify({"erro": "Email ou senha incorretos", "codigo": 401}), 401

    ### o token vale por 2 horas
    validade = datetime.now(timezone.utc) + timedelta(hours=2)
    conteudo_token = {"usuario_id": usuario.id, "exp": validade}
    token = jwt.encode(conteudo_token, app.config["SECRET_KEY"], algorithm="HS256")

    return jsonify({"mensagem": "Login realizado!", "token": token}), 200


def token_obrigatorio(funcao):
    ### decorador que protege as rotas: so entra quem tem token valido
    @wraps(funcao)
    def decorada(*args, **kwargs):
        cabecalho = request.headers.get("Authorization")

        if not cabecalho or not cabecalho.startswith("Bearer "):
            return jsonify({"erro": "Token nao informado", "codigo": 401}), 401

        ### tira a palavra "Bearer " e fica so com o token
        token = cabecalho.replace("Bearer ", "", 1)

        try:
            dados = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
            usuario = db.session.get(Usuario, dados["usuario_id"])
            if usuario is None:
                return jsonify({"erro": "Usuario nao encontrado", "codigo": 401}), 401
        except (JWTError, KeyError):
            return jsonify({"erro": "Token invalido ou expirado", "codigo": 401}), 401

        return funcao(*args, **kwargs)

    return decorada


# ---------------------------------------------------------
# ROTA INICIAL
# ---------------------------------------------------------
@app.route("/", methods=["GET"])
def inicio():
    resposta = {
        "mensagem": "Sistema de Agendamento funcionando!",
        "banco": "SQLite conectado"
    }
    return jsonify(resposta), 200


# ---------------------------------------------------------
# CLIENTES
# ---------------------------------------------------------
@app.route("/clientes", methods=["POST"])
@token_obrigatorio
def cadastrar_cliente():
    dados = request.get_json(silent=True)
    if dados is None:
        dados = {}

    nome = dados.get("nome")
    telefone = dados.get("telefone")

    if not nome or not telefone:
        return jsonify({"erro": "Nome e telefone sao obrigatorios", "codigo": 400}), 400

    novo_cliente = Cliente(nome=nome, telefone=telefone, email=dados.get("email"))
    db.session.add(novo_cliente)
    db.session.commit()

    return jsonify({"mensagem": "Cliente cadastrado!", "id": novo_cliente.id}), 201


@app.route("/clientes", methods=["GET"])
@token_obrigatorio
def listar_clientes():
    clientes = Cliente.query.all()

    lista = []
    for cliente in clientes:
        item = {
            "id": cliente.id,
            "nome": cliente.nome,
            "telefone": cliente.telefone,
            "email": cliente.email
        }
        lista.append(item)

    return jsonify(lista), 200


@app.route("/clientes/<int:id>", methods=["GET"])
@token_obrigatorio
def visualizar_cliente(id):
    cliente = db.session.get(Cliente, id)

    if cliente is None:
        return jsonify({"erro": "Cliente nao encontrado", "codigo": 404}), 404

    resposta = {
        "id": cliente.id,
        "nome": cliente.nome,
        "telefone": cliente.telefone,
        "email": cliente.email
    }
    return jsonify(resposta), 200


@app.route("/clientes/<int:id>", methods=["DELETE"])
@token_obrigatorio
def excluir_cliente(id):
    cliente = db.session.get(Cliente, id)

    if cliente is None:
        return jsonify({"erro": "Cliente nao encontrado", "codigo": 404}), 404

    ### nao deixa excluir cliente que ja tem agendamento
    agendamento = Agendamento.query.filter_by(cliente_id=id).first()
    if agendamento:
        return jsonify({
            "erro": "Cliente possui agendamentos e nao pode ser excluido",
            "codigo": 409
        }), 409

    db.session.delete(cliente)
    db.session.commit()

    return jsonify({"mensagem": "Cliente excluido!"}), 200


# ---------------------------------------------------------
# AGENDAMENTOS
# ---------------------------------------------------------
@app.route("/agendamentos", methods=["POST"])
@token_obrigatorio
def cadastrar_agendamento():
    dados = request.get_json(silent=True)
    if dados is None:
        dados = {}

    data_hora_texto = dados.get("data_hora")
    cliente_id = dados.get("cliente_id")

    if not data_hora_texto or not cliente_id:
        return jsonify({"erro": "Informe data_hora e cliente_id", "codigo": 400}), 400

    ### confere se o cliente existe
    cliente = db.session.get(Cliente, cliente_id)
    if cliente is None:
        return jsonify({"erro": "Cliente nao encontrado", "codigo": 404}), 404

    ### converte o texto para data e hora
    try:
        data_hora = datetime.fromisoformat(data_hora_texto)
    except (ValueError, TypeError):
        return jsonify({
            "erro": "Data invalida. Use AAAA-MM-DDTHH:MM:SS",
            "codigo": 400
        }), 400

    ### confere se ja existe agendamento ativo nesse horario
    conflito = Agendamento.query.filter_by(data_hora=data_hora, status="Agendado").first()
    if conflito:
        return jsonify({"erro": "Horario ja ocupado", "codigo": 409}), 409

    novo_agendamento = Agendamento(
        data_hora=data_hora,
        descricao=dados.get("descricao", ""),
        cliente_id=cliente.id
    )
    db.session.add(novo_agendamento)
    db.session.commit()

    return jsonify({"mensagem": "Agendamento criado!", "id": novo_agendamento.id}), 201


@app.route("/agendamentos", methods=["GET"])
@token_obrigatorio
def listar_agendamentos():
    agendamentos = Agendamento.query.all()

    lista = []
    for agendamento in agendamentos:
        item = {
            "id": agendamento.id,
            "data_hora": agendamento.data_hora.isoformat(),
            "descricao": agendamento.descricao,
            "status": agendamento.status,
            "cliente_id": agendamento.cliente_id
        }
        lista.append(item)

    return jsonify(lista), 200


@app.route("/agendamentos/<int:id>", methods=["DELETE"])
@token_obrigatorio
def cancelar_agendamento(id):
    agendamento = db.session.get(Agendamento, id)

    if agendamento is None:
        return jsonify({"erro": "Agendamento nao encontrado", "codigo": 404}), 404

    ### nao apaga do banco, so muda o status para cancelado
    agendamento.status = "Cancelado"
    db.session.commit()

    return jsonify({"mensagem": "Agendamento cancelado!"}), 200


# ---------------------------------------------------------
# EXECUCAO
# ---------------------------------------------------------
if __name__ == "__main__":
    print("\nROTAS DISPONIVEIS:")
    print(app.url_map)
    app.run(debug=True)



#⠀⠀⠀⠀⠀⢸⠓⢄⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠀⠀⢸⠀⠀⠑⢤⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠀⠀⢸⡆⠀⠀⠀⠙⢤⡷⣤⣦⣀⠤⠖⠚⡿⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⣠⡿⠢⢄⡀⠀⡇⠀⠀⠀⠀⠀⠉⠀⠀⠀⠀⠀⠸⠷⣶⠂⠀⠀⠀⣀⣀⠀⠀⠀
#⢸⣃⠀⠀⠉⠳⣷⠞⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠉⠉⠉⠉⠉⠉⠉⢉⡭⠋
#⠀⠘⣆⠀⠀⠀⠁⠀⢀⡄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡴⠋⠀⠀
#⠀⠀⠘⣦⠆⠀⠀⢀⡎⢹⡀⠀⠀⠀⠀⠀⠀⠀⠀⡀⠀⠀⡀⣠⠔⠋⠀⠀⠀⠀
#⠀⠀⠀⡏⠀⠀⣆⠘⣄⠸⢧⠀⠀⠀⠀⢀⣠⠖⢻⠀⠀⠀⣿⢥⣄⣀⣀⣀⠀⠀
#⠀⠀⢸⠁⠀⠀⡏⢣⣌⠙⠚⠀⠀⠠⣖⡛⠀⣠⠏⠀⠀⠀⠇⠀⠀⠀⠀⢙⣣⠄
#⠀⠀⢸⡀⠀⠀⠳⡞⠈⢻⠶⠤⣄⣀⣈⣉⣉⣡⡔⠀⠀⢀⠀⠀⣀⡤⠖⠚⠀⠀
#⠀⠀⡼⣇⠀⠀⠀⠙⠦⣞⡀⠀⢀⡏⠀⢸⣣⠞⠀⠀⠀⡼⠚⠋⠁⠀⠀⠀⠀⠀
#⠀⢰⡇⠙⠀⠀⠀⠀⠀⠀⠉⠙⠚⠒⠚⠉⠀⠀⠀⠀⡼⠁⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⢧⡀⠀⢠⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⣞⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠙⣶⣶⣿⠢⣄⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠀⠉⠀⠀⠀⠙⢿⣳⠞⠳⡄⠀⠀⠀⢀⡞⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠀⠀⠹⣄⣀⡤⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀