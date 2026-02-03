import os
from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate
from app.models import db, Usuario
from config import config

def create_app():
    app = Flask(__name__)

    # 1. Configuração
    config_name = os.environ.get('FLASK_ENV', 'development')
    app.config.from_object(config.get(config_name, config['default']))

    # 2. Inicializar extensões
    db.init_app(app)
    Migrate(app, db) 

    # 3. Configurar Flask-Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Por favor, faça login para acessar esta página.'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return Usuario.query.get(int(user_id))

   
    from app.blueprints.auth import auth_bp
    from app.blueprints.main import main_bp
    from app.blueprints.produtos import produtos_bp
    from app.blueprints.movimentos import movimentos_bp
    from app.blueprints.caixa import caixa_bp
    from app.blueprints.relatorios import relatorios_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(produtos_bp)
    app.register_blueprint(movimentos_bp)
    app.register_blueprint(caixa_bp)
    app.register_blueprint(relatorios_bp)

   
    with app.app_context():
        
        from app.services.auth_service import AuthService
        AuthService.criar_usuarios_padrao()

    return app