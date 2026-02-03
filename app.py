import os
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from flask import session

app = Flask __name__)
app.secret_key = 'Ryanlima012347' #chave secreta para sessões

# --- Configuração ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "estoque.db")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# --- Modelos ---
class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    categoria = db.Column(db.String(50), default="Geral")
    qtd = db.Column(db.Integer, default=0)
    valor_compra = db.Column(db.Float, nullable=False)
    valor_venda = db.Column(db.Float, nullable=False)

class Movimento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)  # 'entrada' ou 'saida'
    quantidade = db.Column(db.Integer, nullable=False)
    valor_unitario = db.Column(db.Float, nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    produto = db.relationship('Produto', backref=db.backref('movimentos', lazy=True))


with app.app_context():
    db.create_all()


@app.route("/")
def index():
    produtos = Produto.query.all()
    

    if 'saldo_inicial' not in session:
        return render_template("index.html", produtos=produtos, caixa=None)

    
    todos_movimentos = Movimento.query.all()
    
    vendas_mov = [m for m in todos_movimentos if m.tipo == 'saida']
    entradas_mov = [m for m in todos_movimentos if m.tipo == 'entrada']
    
    total_entradas = sum(m.quantidade * m.valor_unitario for m in vendas_mov)
    total_saidas = sum(m.quantidade * m.valor_unitario for m in entradas_mov)
    

    stats = db.session.query(
        Produto.categoria,
        db.func.sum(Movimento.quantidade * Movimento.valor_unitario)
    ).join(Movimento, Produto.id == Movimento.produto_id)\
     .filter(Movimento.tipo == 'saida')\
     .group_by(Produto.categoria).all()
    
    labels = [s[0] for s in stats] if stats else ["Sem Vendas"]
    valores = [float(s[1]) for s in stats] if stats else [0]

    
    quantidade_vendas = len(vendas_mov)
    ticket_medio = total_entradas / quantidade_vendas if quantidade_vendas > 0 else 0.0
    
    saldo_inicial = float(session.get('saldo_inicial', 0.0))
    
    caixa = {
        'saldo_inicial': saldo_inicial,
        'total_entradas': total_entradas,
        'total_saidas': total_saidas,
        'saldo_calculado': saldo_inicial + total_entradas - total_saidas,
        'ticket_medio': ticket_medio
    }

    return render_template("index.html", 
                           produtos=produtos, 
                           caixa=caixa, 
                           labels=labels, 
                           valores=valores)

@app.route("/cadastrar", methods=["POST"])
def cadastrar():
    nome = request.form.get("nome")
    categoria = request.form.get("categoria", "Geral")
    qtd = int(request.form.get("quantidade"))
    valor_compra = float(request.form.get("valor_compra"))
    valor_venda = float(request.form.get("valor_venda"))

    produto = Produto(nome=nome, qtd=qtd, valor_compra=valor_compra, valor_venda=valor_venda)
    db.session.add(produto)
    db.session.commit()

    # Registrar movimento de entrada inicial
    movimento = Movimento(produto_id=produto.id, tipo='entrada', quantidade=qtd, valor_unitario=valor_compra)
    db.session.add(movimento)
    db.session.commit()

    return redirect(url_for("index"))

@app.route("/entrada/<int:id>", methods=["POST"])
def entrada(id):
    produto = Produto.query.get(id)
    qtd = int(request.form.get("quantidade"))
    produto.qtd += qtd
    db.session.commit()

    movimento = Movimento(produto_id=id, tipo='entrada', quantidade=qtd, valor_unitario=produto.valor_compra)
    db.session.add(movimento)
    db.session.commit()
    return redirect(url_for("index"))

@app.route("/saida/<int:id>", methods=["POST"])
def saida(id):
    produto = Produto.query.get(id)
    qtd = int(request.form.get("quantidade"))
    if qtd <= produto.qtd:
        produto.qtd -= qtd
        db.session.commit()

        movimento = Movimento(produto_id=id, tipo='saida', quantidade=qtd, valor_unitario=produto.valor_venda)
        db.session.add(movimento)
        db.session.commit()
    return redirect(url_for("index"))

@app.route("/limpar")
def limpar():
    db.session.query(Movimento).delete()
    db.session.query(Produto).delete()
    db.session.commit()
    return redirect(url_for("index"))

# --- Relatórios diário e semanal ---
@app.route("/relatorio")
def relatorio():
    hoje = datetime.today()
    semana_atras = hoje - timedelta(days=7)

    produtos = Produto.query.all()
    relatorio_diario = []
    relatorio_semanal = []

    for p in produtos:
        # Movimentos do dia
        movimentos_dia = Movimento.query.filter(
            Movimento.produto_id==p.id,
            Movimento.data >= hoje.replace(hour=0, minute=0, second=0, microsecond=0)
        ).all()
        total_gasto_dia = sum(m.quantidade*m.valor_unitario for m in movimentos_dia if m.tipo=='entrada')
        total_ganho_dia = sum(m.quantidade*m.valor_unitario for m in movimentos_dia if m.tipo=='saida')
        relatorio_diario.append({
            'nome': p.nome,
            'total_gasto': total_gasto_dia,
            'total_ganho': total_ganho_dia
        })

        # Movimentos da semana
        movimentos_semana = Movimento.query.filter(
            Movimento.produto_id==p.id,
            Movimento.data >= semana_atras
        ).all()
        total_gasto_sem = sum(m.quantidade*m.valor_unitario for m in movimentos_semana if m.tipo=='entrada')
        total_ganho_sem = sum(m.quantidade*m.valor_unitario for m in movimentos_semana if m.tipo=='saida')
        relatorio_semanal.append({
            'nome': p.nome,
            'total_gasto': total_gasto_sem,
            'total_ganho': total_ganho_sem
        })

    return render_template(
        "relatorio.html",
        relatorio_diario=relatorio_diario,
        relatorio_semanal=relatorio_semanal
    )

@app.route("/abrir_caixa", methods=["POST"])
def abrir_caixa():
    saldo = request.form.get("saldo_inicial", 0.0)
    session['saldo_inicial'] = saldo
    return redirect(url_for("index"))

@app.route("/fechar_caixa", methods=["POST"])
def fechar_caixa():
    session.pop('saldo_inicial', None)  
    return redirect(url_for("index"))

# --- Executar app ---
if __name__ == "__main__":
    app.run(debug=True)
