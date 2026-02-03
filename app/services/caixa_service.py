from datetime import datetime
from decimal import Decimal
from sqlalchemy import func, case
from app.models import db, Caixa, MovimentoCaixa

class CaixaService:
    """
    Sênior Note: Centraliza a lógica de negócio do fluxo de caixa.
    Evitamos lógica de cálculo no Controller para manter o código testável.
    """

    @staticmethod
    def abrir_caixa(saldo_inicial=0.0, observacao_abertura=None):
        if CaixaService.obter_caixa_aberto():
            raise ValueError("Já existe um caixa aberto. Feche o atual antes de abrir um novo.")

        # Usamos Decimal para evitar erros de ponto flutuante
        caixa = Caixa(
            saldo_inicial=Decimal(str(saldo_inicial)),
            status='aberto',
            observacao_abertura=observacao_abertura,
            data_abertura=datetime.utcnow()
        )
        db.session.add(caixa)
        db.session.commit()
        return caixa

    @staticmethod
    def registrar_movimento(caixa_id, tipo, categoria, descricao, valor, forma_pagamento=None):
        caixa = Caixa.query.get(caixa_id)
        if not caixa or caixa.status != 'aberto':
            raise ValueError("Operação negada: Caixa inexistente ou já encerrado.")

        movimento = MovimentoCaixa(
            caixa_id=caixa_id,
            tipo=tipo.lower(), # Normalização de dados
            categoria=categoria,
            descricao=descricao,
            valor=Decimal(str(valor)),
            forma_pagamento=forma_pagamento,
            data=datetime.utcnow()
        )
        
        db.session.add(movimento)
        return movimento

    @staticmethod
    def obter_resumo_valores(caixa_id):
        """
        MÉTODO NOVO: Agregação via Banco de Dados. Evita carregamento desnecessário de objetos na memória.
        """
        resumo = db.session.query(
            func.sum(case((MovimentoCaixa.tipo == 'entrada', MovimentoCaixa.valor), else_=0)).label('entradas'),
            func.sum(case((MovimentoCaixa.tipo == 'saida', MovimentoCaixa.valor), else_=0)).label('saidas'),
            func.sum(case((
                (MovimentoCaixa.tipo == 'entrada') & (MovimentoCaixa.categoria == 'venda'), 
                MovimentoCaixa.valor
            ), else_=0)).label('faturamento_bruto')
        ).filter(MovimentoCaixa.caixa_id == caixa_id).first()

        return {
            "total_entradas": resumo.entradas or Decimal('0.00'),
            "total_saidas": resumo.saidas or Decimal('0.00'),
            "faturamento_bruto": resumo.faturamento_bruto or Decimal('0.00')
        }

    @staticmethod
    def fechar_caixa(caixa_id, observacao=None):
        """Encerra o turno do caixa e congela o saldo final para histórico."""
        caixa = Caixa.query.filter_by(id=caixa_id, status='aberto').first()
        if not caixa:
            raise ValueError("Caixa não encontrado ou já se encontra fechado.")

        
        resumo = CaixaService.obter_resumo_valores(caixa_id)
        
        
        saldo_inicial_dec = Decimal(str(caixa.saldo_inicial or 0))
        caixa.saldo_final = saldo_inicial_dec + resumo['total_entradas'] - resumo['total_saidas']
        
        caixa.status = 'fechado'
        caixa.data_fechamento = datetime.utcnow()
        caixa.observacao = observacao
        
        db.session.commit()
        return {
            "caixa": caixa,
            "resumo": resumo
        }

    @staticmethod
    def obter_caixa_aberto():
        """MÉTODO QUE ESTAVA FALTANDO: Retorna o caixa com status 'aberto'."""
        return Caixa.query.filter_by(status='aberto').first()

    @staticmethod
    def listar_movimentos_caixa(caixa_id):
        """Retorna o histórico de operações do turno atual."""
        return MovimentoCaixa.query.filter_by(caixa_id=caixa_id).order_by(MovimentoCaixa.data.desc()).all()
    
    @staticmethod
    def listar_historico_fechamentos():
        return Caixa.query.filter_by(status='fechado').order_by(Caixa.data_fechamento.desc()).all()
    
    @staticmethod
    def registrar_venda(caixa_id, valor, forma_pagamento):
        
        return CaixaService.registrar_movimento(
            caixa_id=caixa_id,
            tipo='entrada',
            categoria='venda',
            descricao=f'Venda PDV - {forma_pagamento}',
            valor=valor,
            forma_pagamento=forma_pagamento
        )