from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS
import os
import subprocess
import signal
import logging
from datetime import datetime
import smtplib
import random
import string
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
CORS(app)

LOG_FILE = "app.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Load .env file if exists
ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
if os.path.exists(ENV_FILE):
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key.strip()] = value.strip()

# Email Configuration
SMTP_HOST = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
SMTP_USER = os.environ.get('SMTP_USER', '')
SMTP_PASS = os.environ.get('SMTP_PASS', '')
EMAIL_FROM = os.environ.get('EMAIL_FROM', SMTP_USER)

logger.info(f"[CONFIG] SMTP_USER: {SMTP_USER}")
logger.info(f"[CONFIG] SMTP_HOST: {SMTP_HOST}:{SMTP_PORT}")

# Verification codes storage (in-memory for demo, use Redis/DB in production)
verification_codes = {}

def generate_code():
    return ''.join(random.choices(string.digits, k=6))

def send_email(to_email, subject, html_content):
    logger.info(f"[EMAIL] Tentative d'envoi à: {to_email}")
    
    if not SMTP_USER or not SMTP_PASS:
        logger.warning(f"[EMAIL] SMTP non configuré. Email simulé pour {to_email}")
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"ARIS Manager <{EMAIL_FROM}>"
        msg['To'] = to_email
        
        text_part = MIMEText(html_content.replace('<br>', '\n').replace('<h1>', '').replace('</h1>', '').replace('<p>', '').replace('</p>', ''), 'plain')
        html_part = MIMEText(html_content, 'html')
        
        msg.attach(text_part)
        msg.attach(html_part)
        
        logger.info(f"[EMAIL] Connexion SMTP à {SMTP_HOST}:{SMTP_PORT}")
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        
        logger.info(f"[EMAIL] SUCCES - Email envoyé à {to_email}")
        return True
    except Exception as e:
        logger.error(f"[EMAIL] ERREUR d'envoi à {to_email}: {e}")
        return False

def send_verification_email(email, code):
    html = f"""
    <html>
    <body style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; padding: 20px;">
        <div style="background: #007bff; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0;">
            <h1>ARIS Manager</h1>
        </div>
        <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #dee2e6;">
            <h2 style="color: #333;">Vérification de votre email</h2>
            <p>Bonjour,</p>
            <p>Votre code de vérification est :</p>
            <div style="background: #fff; border: 2px dashed #007bff; padding: 20px; text-align: center; margin: 20px 0;">
                <h1 style="color: #007bff; margin: 0; letter-spacing: 10px; font-size: 36px;">{code}</h1>
            </div>
            <p style="color: #666; font-size: 14px;">Ce code expire dans 10 minutes.</p>
            <hr style="border: none; border-top: 1px solid #dee2e6; margin: 20px 0;">
            <p style="color: #999; font-size: 12px;">ARIS Concept Company</p>
        </div>
    </body>
    </html>
    """
    return send_email(email, "Code de vérification ARIS Manager", html)

# Configuration
JAR_PATH = "./api.jar"
JAVA_COMMAND = [
    "java", 
    "-Xmx6g",
    "-Xms2g",
    "-Xss1g",
    "-XX:+UseG1GC",
    "-XX:InitiatingHeapOccupancyPercent=20",
    "-XX:MaxGCPauseMillis=200",
    "-jar", 
    JAR_PATH
]
APP_PROCESS = None

# Chemin vers le dossier contenant les images
IMAGE_FOLDER = "./images"


if not os.path.exists(IMAGE_FOLDER):
    os.makedirs(IMAGE_FOLDER)

LOG_FILE = "app.log"
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Ajouter la date de démarrage
start_time = datetime.now()
logging.info(f"L'application Flask a démarré à {start_time.strftime('%Y-%m-%d %H:%M:%S')}")


def start_application():
    global APP_PROCESS
    if APP_PROCESS and APP_PROCESS.poll() is None:
        return "L'application est déjà en cours d'exécution."

    APP_PROCESS = subprocess.Popen(JAVA_COMMAND, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    while True:
        line = APP_PROCESS.stdout.readline()
        if line == b'' and APP_PROCESS.poll() is not None:
            error_message = APP_PROCESS.stderr.read().decode('utf-8').strip()
            return f"Erreur lors du démarrage : {error_message}"

        if line:
            line = line.decode('utf-8').strip()
            print(f"LOG: {line}")

            if "Tomcat started" in line or "Started Application" in line:
                return f"Application démarrée avec PID {APP_PROCESS.pid}"

    return "Échec du démarrage de l'application."


def stop_application():
    global APP_PROCESS
    if not APP_PROCESS or APP_PROCESS.poll() is not None:
        return "Aucune application en cours d'exécution."

    os.kill(APP_PROCESS.pid, signal.SIGTERM)
    APP_PROCESS.wait()
    APP_PROCESS = None
    return "Application arrêtée avec succès."


def restart_application():
    stop_message = stop_application()
    start_message = start_application()
    return f"{stop_message}\n{start_message}"


def get_application_status():
    global APP_PROCESS
    if APP_PROCESS and APP_PROCESS.poll() is None:
        return f"L'application est en cours d'exécution (PID {APP_PROCESS.pid})."
    return "L'application est arrêtée."


@app.route('/start', methods=['GET'])
def start():
    response = start_application()
    return jsonify({"message": response})


@app.route('/stop', methods=['GET'])
def stop():
    response = stop_application()
    return jsonify({"message": response})


@app.route('/restart', methods=['GET'])
def restart():
    response = restart_application()
    return jsonify({"message": response})


@app.route('/status', methods=['GET'])
def status():
    response = get_application_status()
    return jsonify({"message": response})


@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "message": "Bienvenue ! Utilisez les endpoints suivants pour contrôler l'application Spring Boot :",
        "routes": ["/start", "/stop", "/restart", "/status", "/images/<filename>"]
    })


@app.route('/images/<filename>', methods=['GET'])
def get_image(filename):
    """
    Serve une image spécifique depuis le dossier IMAGE_FOLDER.
    """
    try:
        return send_from_directory(IMAGE_FOLDER, filename)
    except FileNotFoundError:
        return jsonify({"error": "Image non trouvée"}), 404


POSTES_DATA = [
    {"id": 1, "nom": "Développeur", "poste": "Développeur"},
    {"id": 2, "nom": "Designer", "poste": "Designer"},
    {"id": 3, "nom": "Manager", "poste": "Manager"},
    {"id": 4, "nom": "Comptable", "poste": "Comptable"},
    {"id": 5, "nom": "RH", "poste": "RH"},
    {"id": 6, "nom": "Technicien", "poste": "Technicien"},
]

EMPLOYES_DATA = [
    {"id": 1, "nom": "Jean Dupont", "email": "jean@exemple.com", "poste": "Développeur"},
    {"id": 2, "nom": "Marie Martin", "email": "marie@exemple.com", "poste": "Designer"},
]


@app.route('/api/login', methods=['POST'])
def api_login():
    return jsonify({"token": "mock-token-123", "message": "Connexion réussie"})


@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    email = data.get('email')
    
    logger.info(f"[REGISTER] Demande d'inscription pour: {email}")
    
    if not email:
        return jsonify({"error": "Email requis"}), 400
    
    code = generate_code()
    verification_codes[email] = {
        "code": code,
        "expires": datetime.now().timestamp() + 600,  # 10 minutes
        "data": data
    }
    
    logger.info(f"[REGISTER] Code généré pour {email}: {code}")
    
    sent = send_verification_email(email, code)
    
    if sent:
        logger.info(f"[REGISTER] Email envoyé avec succès à {email}")
        return jsonify({
            "message": "Code de vérification envoyé",
            "email": email
        })
    else:
        logger.warning(f"[REGISTER] Email NON envoyé à {email}, code en debug: {code}")
        return jsonify({
            "message": "Code de vérification envoyé (mode simulation)",
            "debug_code": code,
            "email": email
        })


@app.route('/api/verify', methods=['POST'])
def api_verify():
    data = request.get_json()
    email = data.get('email')
    code = data.get('code')
    
    if not email or not code:
        return jsonify({"error": "Email et code requis"}), 400
    
    record = verification_codes.get(email)
    
    if not record:
        return jsonify({"error": "Aucune demande de vérification pour cet email"}), 400
    
    if datetime.now().timestamp() > record["expires"]:
        del verification_codes[email]
        return jsonify({"error": "Code expiré"}), 400
    
    if record["code"] != code:
        return jsonify({"error": "Code invalide"}), 400
    
    # Code is valid - you would typically create the user in the database here
    del verification_codes[email]
    
    return jsonify({
        "verified": True,
        "message": "Email vérifié avec succès"
    })


@app.route('/api/postes', methods=['GET'])
def api_postes():
    return jsonify(POSTES_DATA)


@app.route('/postes', methods=['GET'])
def postes():
    return jsonify(POSTES_DATA)


@app.route('/employe/all', methods=['GET'])
def employe_all():
    return jsonify(EMPLOYES_DATA)


@app.route('/employe/<int:emp_id>', methods=['GET'])
def employe_by_id(emp_id):
    emp = next((e for e in EMPLOYES_DATA if e["id"] == emp_id), None)
    if emp:
        return jsonify(emp)
    return jsonify({"error": "Employé non trouvé"}), 404


# Ne pas démarrer automatiquement le JAR
# start_application()

print(f"L'application Flask a démarré à {start_time.strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    logging.info(f"L'application Flask(Main) a démarré à {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"L'application Flask a démarré à {start_time.strftime('%Y-%m-%d %H:%M:%S')}")

    app.run(host='0.0.0.0', port=8082)
