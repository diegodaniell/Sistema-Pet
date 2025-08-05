from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import uuid
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sua_chave_secreta_aqui'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///petshop.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
# Tela inicial com login e senha

# Criar pasta de uploads se não existir
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# Decorator para verificar se o usuário está logado
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('usuario_logado'):
            flash('Por favor, faça login para acessar esta página.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Filtro personalizado para quebrar linhas
@app.template_filter('nl2br')
def nl2br(value):
    if value:
        return value.replace('\n', '<br>')
    return value

# Modelo do Produto
class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo_sequencial = db.Column(db.String(20), unique=True, nullable=False)
    codigo_barras = db.Column(db.String(50), unique=True, nullable=False)
    nome = db.Column(db.String(200), nullable=False)
    preco_custo = db.Column(db.Float, nullable=False)
    preco_venda = db.Column(db.Float, nullable=False)
    imagem = db.Column(db.String(200))
    data_cadastro = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'codigo_sequencial': self.codigo_sequencial,
            'codigo_barras': self.codigo_barras,
            'nome': self.nome,
            'preco_custo': self.preco_custo,
            'preco_venda': self.preco_venda,
            'imagem': self.imagem,
            'data_cadastro': self.data_cadastro.strftime('%d/%m/%Y %H:%M')
        }

# Modelo do Tutor
class Tutor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(200), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False)  # CPF único
    email = db.Column(db.String(120), unique=True, nullable=False)
    telefone = db.Column(db.String(20))
    data_cadastro = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacionamento com pets
    pets = db.relationship('Pet', backref='tutor', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'nome': self.nome,
            'cpf': self.cpf,
            'email': self.email,
            'telefone': self.telefone,
            'data_cadastro': self.data_cadastro.strftime('%d/%m/%Y %H:%M')
        }

# Modelo do Pet
class Pet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    especie = db.Column(db.String(50), nullable=False)  # Cão, Gato, etc.
    raca = db.Column(db.String(100))
    data_nascimento = db.Column(db.Date)
    peso = db.Column(db.Float)  # em kg
    historico = db.Column(db.Text)  # Histórico médico/comportamental
    tutor_id = db.Column(db.Integer, db.ForeignKey('tutor.id'), nullable=False)
    data_cadastro = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacionamento com imagens
    imagens = db.relationship('PetImagem', backref='pet', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'nome': self.nome,
            'especie': self.especie,
            'raca': self.raca,
            'data_nascimento': self.data_nascimento.strftime('%d/%m/%Y') if self.data_nascimento else None,
            'peso': self.peso,
            'historico': self.historico,
            'tutor_id': self.tutor_id,
            'data_cadastro': self.data_cadastro.strftime('%d/%m/%Y %H:%M')
        }

# Modelo para imagens dos pets
class PetImagem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome_arquivo = db.Column(db.String(200), nullable=False)
    descricao = db.Column(db.String(200))
    data_upload = db.Column(db.DateTime, default=datetime.utcnow)
    pet_id = db.Column(db.Integer, db.ForeignKey('pet.id'), nullable=False)

# Rotas
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        # Usuário e senha fixos para exemplo
        if username == 'admin' and password == 'senha123':
            session['usuario_logado'] = username
            return redirect(url_for('dashboard'))
        else:
            flash('Usuário ou senha inválidos.', 'danger')
            return render_template('login.html')
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    produtos = Produto.query.order_by(Produto.data_cadastro.desc()).all()
    return render_template('dashboard.html', produtos=produtos)

@app.route('/logout')
def logout():
    session.pop('usuario_logado', None)
    flash('Logout realizado com sucesso.', 'success')
    return redirect(url_for('login'))

@app.route('/produtos')
@login_required
def index():
    produtos = Produto.query.order_by(Produto.data_cadastro.desc()).all()
    return render_template('index.html', produtos=produtos)

@app.route('/produto/novo', methods=['GET', 'POST'])
@login_required
def novo_produto():
    if request.method == 'POST':
        try:
            # Gerar código sequencial automático
            ultimo_produto = Produto.query.order_by(Produto.id.desc()).first()
            if ultimo_produto:
                ultimo_codigo = int(ultimo_produto.codigo_sequencial)
                novo_codigo = str(ultimo_codigo + 1).zfill(6)
            else:
                novo_codigo = '000001'

            # Processar imagem
            imagem = request.files.get('imagem')
            nome_arquivo = None
            if imagem and imagem.filename:
                nome_arquivo = f"{uuid.uuid4()}_{secure_filename(imagem.filename)}"
                imagem.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo))

            produto = Produto(
                codigo_sequencial=novo_codigo,
                codigo_barras=request.form['codigo_barras'],
                nome=request.form['nome'],
                preco_custo=float(request.form['preco_custo']),
                preco_venda=float(request.form['preco_venda']),
                imagem=nome_arquivo
            )
            
            db.session.add(produto)
            db.session.commit()
            flash('Produto cadastrado com sucesso!', 'success')
            return redirect(url_for('index'))
            
        except Exception as e:
            flash(f'Erro ao cadastrar produto: {str(e)}', 'error')
            db.session.rollback()
    
    return render_template('novo_produto.html')

@app.route('/produto/<int:id>')
@login_required
def visualizar_produto(id):
    produto = Produto.query.get_or_404(id)
    return render_template('visualizar_produto.html', produto=produto)

@app.route('/produto/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_produto(id):
    produto = Produto.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            produto.codigo_barras = request.form['codigo_barras']
            produto.nome = request.form['nome']
            produto.preco_custo = float(request.form['preco_custo'])
            produto.preco_venda = float(request.form['preco_venda'])
            
            # Processar nova imagem se fornecida
            imagem = request.files.get('imagem')
            if imagem and imagem.filename:
                # Remover imagem antiga se existir
                if produto.imagem:
                    try:
                        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], produto.imagem))
                    except:
                        pass
                
                nome_arquivo = f"{uuid.uuid4()}_{secure_filename(imagem.filename)}"
                imagem.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo))
                produto.imagem = nome_arquivo
            
            db.session.commit()
            flash('Produto atualizado com sucesso!', 'success')
            return redirect(url_for('visualizar_produto', id=produto.id))
            
        except Exception as e:
            flash(f'Erro ao atualizar produto: {str(e)}', 'error')
            db.session.rollback()
    
    return render_template('editar_produto.html', produto=produto)

@app.route('/produto/<int:id>/excluir', methods=['POST'])
@login_required
def excluir_produto(id):
    produto = Produto.query.get_or_404(id)
    
    try:
        # Remover imagem se existir
        if produto.imagem:
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], produto.imagem))
            except:
                pass
        
        db.session.delete(produto)
        db.session.commit()
        flash('Produto excluído com sucesso!', 'success')
    except Exception as e:
        flash(f'Erro ao excluir produto: {str(e)}', 'error')
        db.session.rollback()
    
    return redirect(url_for('index'))

@app.route('/api/produtos')
@login_required
def api_produtos():
    produtos = Produto.query.all()
    return jsonify([produto.to_dict() for produto in produtos])

@app.route('/buscar')
@login_required
def buscar_produtos():
    termo = request.args.get('q', '')
    if termo:
        produtos = Produto.query.filter(
            (Produto.nome.contains(termo)) |
            (Produto.codigo_barras.contains(termo)) |
            (Produto.codigo_sequencial.contains(termo))
        ).all()
    else:
        produtos = Produto.query.all()
    
    return render_template('index.html', produtos=produtos, termo_busca=termo)

# Rotas para Tutores
@app.route('/tutores')
@login_required
def listar_tutores():
    tutores = Tutor.query.order_by(Tutor.data_cadastro.desc()).all()
    return render_template('tutores.html', tutores=tutores)

@app.route('/tutor/novo', methods=['GET', 'POST'])
@login_required
def novo_tutor():
    if request.method == 'POST':
        try:
            tutor = Tutor(
                nome=request.form['nome'],
                cpf=request.form['cpf'],
                email=request.form['email'],
                telefone=request.form['telefone']
            )
            db.session.add(tutor)
            db.session.commit()
            flash('Tutor cadastrado com sucesso!', 'success')
            return redirect(url_for('listar_tutores'))
        except Exception as e:
            flash(f'Erro ao cadastrar tutor: {str(e)}', 'error')
            db.session.rollback()
    return render_template('novo_tutor.html')

@app.route('/tutor/<int:id>')
@login_required
def visualizar_tutor(id):
    tutor = Tutor.query.get_or_404(id)
    return render_template('visualizar_tutor.html', tutor=tutor)

@app.route('/tutor/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_tutor(id):
    tutor = Tutor.query.get_or_404(id)
    if request.method == 'POST':
        try:
            tutor.nome = request.form['nome']
            tutor.cpf = request.form['cpf']
            tutor.email = request.form['email']
            tutor.telefone = request.form['telefone']
            db.session.commit()
            flash('Tutor atualizado com sucesso!', 'success')
            return redirect(url_for('visualizar_tutor', id=tutor.id))
        except Exception as e:
            flash(f'Erro ao atualizar tutor: {str(e)}', 'error')
            db.session.rollback()
    return render_template('editar_tutor.html', tutor=tutor)

@app.route('/tutor/<int:id>/excluir', methods=['POST'])
@login_required
def excluir_tutor(id):
    tutor = Tutor.query.get_or_404(id)
    try:
        db.session.delete(tutor)
        db.session.commit()
        flash('Tutor excluído com sucesso!', 'success')
    except Exception as e:
        flash(f'Erro ao excluir tutor: {str(e)}', 'error')
        db.session.rollback()
    return redirect(url_for('listar_tutores'))

# Rotas para Pets
@app.route('/tutor/<int:tutor_id>/pets')
@login_required
def listar_pets(tutor_id):
    tutor = Tutor.query.get_or_404(tutor_id)
    return render_template('pets.html', tutor=tutor)

@app.route('/tutor/<int:tutor_id>/pet/novo', methods=['GET', 'POST'])
@login_required
def novo_pet(tutor_id):
    tutor = Tutor.query.get_or_404(tutor_id)
    if request.method == 'POST':
        try:
            pet = Pet(
                nome=request.form['nome'],
                especie=request.form['especie'],
                raca=request.form['raca'],
                data_nascimento=datetime.strptime(request.form['data_nascimento'], '%Y-%m-%d').date() if request.form['data_nascimento'] else None,
                peso=float(request.form['peso']) if request.form['peso'] else None,
                historico=request.form['historico'],
                tutor_id=tutor_id
            )
            db.session.add(pet)
            db.session.commit()
            flash('Pet cadastrado com sucesso!', 'success')
            return redirect(url_for('listar_pets', tutor_id=tutor_id))
        except Exception as e:
            flash(f'Erro ao cadastrar pet: {str(e)}', 'error')
            db.session.rollback()
    return render_template('novo_pet.html', tutor=tutor)

@app.route('/pet/<int:id>')
@login_required
def visualizar_pet(id):
    pet = Pet.query.get_or_404(id)
    return render_template('visualizar_pet.html', pet=pet)

@app.route('/pet/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_pet(id):
    pet = Pet.query.get_or_404(id)
    if request.method == 'POST':
        try:
            pet.nome = request.form['nome']
            pet.especie = request.form['especie']
            pet.raca = request.form['raca']
            pet.data_nascimento = datetime.strptime(request.form['data_nascimento'], '%Y-%m-%d').date() if request.form['data_nascimento'] else None
            pet.peso = float(request.form['peso']) if request.form['peso'] else None
            pet.historico = request.form['historico']
            db.session.commit()
            flash('Pet atualizado com sucesso!', 'success')
            return redirect(url_for('visualizar_pet', id=pet.id))
        except Exception as e:
            flash(f'Erro ao atualizar pet: {str(e)}', 'error')
            db.session.rollback()
    return render_template('editar_pet.html', pet=pet)

@app.route('/pet/<int:id>/excluir', methods=['POST'])
@login_required
def excluir_pet(id):
    pet = Pet.query.get_or_404(id)
    tutor_id = pet.tutor_id
    try:
        db.session.delete(pet)
        db.session.commit()
        flash('Pet excluído com sucesso!', 'success')
    except Exception as e:
        flash(f'Erro ao excluir pet: {str(e)}', 'error')
        db.session.rollback()
    return redirect(url_for('listar_pets', tutor_id=tutor_id))

# Rotas para imagens dos pets
@app.route('/pet/<int:pet_id>/imagens')
@login_required
def listar_imagens_pet(pet_id):
    pet = Pet.query.get_or_404(pet_id)
    return render_template('imagens_pet.html', pet=pet)

@app.route('/pet/<int:pet_id>/imagem/upload', methods=['POST'])
@login_required
def upload_imagem_pet(pet_id):
    pet = Pet.query.get_or_404(pet_id)
    if 'imagem' in request.files:
        imagem = request.files['imagem']
        if imagem.filename:
            nome_arquivo = f"{uuid.uuid4()}_{secure_filename(imagem.filename)}"
            imagem.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo))
            
            pet_imagem = PetImagem(
                nome_arquivo=nome_arquivo,
                descricao=request.form.get('descricao', ''),
                pet_id=pet_id
            )
            db.session.add(pet_imagem)
            db.session.commit()
            flash('Imagem enviada com sucesso!', 'success')
    
    return redirect(url_for('listar_imagens_pet', pet_id=pet_id))

@app.route('/pet/imagem/<int:id>/excluir', methods=['POST'])
@login_required
def excluir_imagem_pet(id):
    imagem = PetImagem.query.get_or_404(id)
    pet_id = imagem.pet_id
    try:
        # Remover arquivo físico
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], imagem.nome_arquivo))
        except:
            pass
        db.session.delete(imagem)
        db.session.commit()
        flash('Imagem excluída com sucesso!', 'success')
    except Exception as e:
        flash(f'Erro ao excluir imagem: {str(e)}', 'error')
        db.session.rollback()
    return redirect(url_for('listar_imagens_pet', pet_id=pet_id))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=8000) 