import uuid
import pytest

from app import app, db, Usuario, Cliente, Agendamento


@pytest.fixture
def ambiente_api():
    ### gera um email diferente a cada teste para nao dar conflito
    email_teste = "teste_" + uuid.uuid4().hex + "@exemplo.com"
    clientes_criados = []

    app.config["TESTING"] = True

    ### cria o usuario de teste direto no banco
    with app.app_context():
        usuario = Usuario(
            nome="Usuario de Teste",
            email=email_teste,
            senha="senha_teste"
        )
        db.session.add(usuario)
        db.session.commit()

    ### faz o login para pegar o token
    cliente_http = app.test_client()
    resposta_login = cliente_http.post(
        "/usuarios/login",
        json={"email": email_teste, "senha": "senha_teste"}
    )
    assert resposta_login.status_code == 200

    token = resposta_login.get_json()["token"]
    headers = {"Authorization": "Bearer " + token}

    ### funcao auxiliar para cadastrar um cliente e guardar o id
    def criar_cliente():
        resposta = cliente_http.post(
            "/clientes",
            json={
                "nome": "Cliente de Teste",
                "telefone": "66999990000",
                "email": "cliente@teste.com"
            },
            headers=headers
        )
        assert resposta.status_code == 201

        cliente_id = resposta.get_json()["id"]
        clientes_criados.append(cliente_id)
        return cliente_id

    ### entrega os dados para os testes usarem
    yield {
        "client": cliente_http,
        "headers": headers,
        "criar_cliente": criar_cliente
    }

    ### limpeza: apaga o que foi criado para nao sujar o banco real
    with app.app_context():
        for cliente_id in clientes_criados:
            Agendamento.query.filter_by(cliente_id=cliente_id).delete()
            cliente = db.session.get(Cliente, cliente_id)
            if cliente:
                db.session.delete(cliente)

        usuario = Usuario.query.filter_by(email=email_teste).first()
        if usuario:
            db.session.delete(usuario)

        db.session.commit()


def test_cadastrar_agendamento_com_sucesso(ambiente_api):
    cliente_id = ambiente_api["criar_cliente"]()

    dados = {
        "cliente_id": cliente_id,
        "data_hora": "2030-05-20T14:00:00",
        "descricao": "Consulta de teste"
    }
    resposta = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )

    assert resposta.status_code == 201
    assert resposta.get_json()["mensagem"] == "Agendamento criado!"


def test_impedir_agendamento_em_horario_ocupado(ambiente_api):
    cliente_id = ambiente_api["criar_cliente"]()

    dados = {
        "cliente_id": cliente_id,
        "data_hora": "2030-05-21T15:00:00",
        "descricao": "Primeiro atendimento"
    }

    ### envia o mesmo agendamento duas vezes
    primeira = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )
    segunda = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )

    assert primeira.status_code == 201
    assert segunda.status_code == 409
    assert segunda.get_json()["erro"] == "Horario ja ocupado"


def test_rejeitar_cliente_inexistente(ambiente_api):
    dados = {
        "cliente_id": 999999999,
        "data_hora": "2030-05-22T10:00:00",
        "descricao": "Teste"
    }
    resposta = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )

    assert resposta.status_code == 404
    assert resposta.get_json()["erro"] == "Cliente nao encontrado"


def test_rejeitar_data_invalida(ambiente_api):
    cliente_id = ambiente_api["criar_cliente"]()

    dados = {
        "cliente_id": cliente_id,
        "data_hora": "data-invalida",
        "descricao": "Teste"
    }
    resposta = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )

    assert resposta.status_code == 400


def test_cancelar_agendamento(ambiente_api):
    cliente_id = ambiente_api["criar_cliente"]()

    ### primeiro cria o agendamento
    dados = {
        "cliente_id": cliente_id,
        "data_hora": "2030-05-23T11:00:00",
        "descricao": "Atendimento para cancelar"
    }
    criacao = ambiente_api["client"].post(
        "/agendamentos",
        json=dados,
        headers=ambiente_api["headers"]
    )
    agendamento_id = criacao.get_json()["id"]

    ### depois cancela
    cancelamento = ambiente_api["client"].delete(
        "/agendamentos/" + str(agendamento_id),
        headers=ambiente_api["headers"]
    )

    assert criacao.status_code == 201
    assert cancelamento.status_code == 200
    assert cancelamento.get_json()["mensagem"] == "Agendamento cancelado!"


def test_bloquear_listagem_sem_token(ambiente_api):
    ### faz a requisicao sem enviar o token
    resposta = ambiente_api["client"].get("/agendamentos")

    assert resposta.status_code == 401
    assert resposta.get_json()["erro"] == "Token nao informado"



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
#⠀⠀⠀⠀⠀⠉⠀⠀⠀⠙⢿⣳⠞⠳⡄⠀⠀⠀⢀⡞⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
#⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠀⠀⠹⣄⣀⡤⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀