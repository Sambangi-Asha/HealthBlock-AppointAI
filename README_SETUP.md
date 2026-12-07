# 🏥 HealthBlock – AppointAI

An intelligent healthcare appointment management and vaccination reminder platform designed to simplify access to Primary Health Centre (PHC) services.

## 📌 Project Overview

HealthBlock is a full-stack healthcare management application that enables users to discover doctors, book appointments, generate digital tokens, manage vaccination reminders and receive automated email notifications through a centralized platform.

## ✨ Key Features

- User registration and authentication
- Personalized patient dashboard
- Doctor discovery and specialist information
- PHC appointment booking
- Automatic digital token generation
- Separate emergency priority tokens
- Appointment confirmation emails
- Vaccination reminder management
- Scheduled vaccination email notifications
- Vaccination reminder progress tracking
- Categorized health tips
- Responsive user interface

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Database Connectivity | PyMySQL |
| Template Engine | Jinja2 |
| Email Service | SMTP |
| Security | Werkzeug, Flask-WTF, Flask-Limiter |
| Deployment Server | Gunicorn |
| Version Control | Git and GitHub |

## 🏗️ System Architecture

```text
User Interface
      |
      v
Flask Application
      |
      +---- Authentication
      +---- Appointment Management
      +---- Token Generation
      +---- Vaccination Reminders
      +---- Email Notifications
      |
      v
MySQL Database
```

## 🔐 Security Features

- Password hashing
- CSRF protection
- Authentication rate limiting
- Session cookie protection
- Parameterized SQL queries
- Server-side input validation
- XSS mitigation
- Environment-based credential management
- SMTP TLS certificate verification

## 📂 Project Structure

```text
HealthBlock-AppointAI/
├── app.py
├── templates/
├── static/
├── requirements.txt
├── healt database.txt
├── send_due_vaccination_reminders.py
├── test_email.py
├── .env.example
├── .gitignore
├── Procfile
├── README_SETUP.md
└── README.md
```

## 🚀 Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Sambangi-Asha/HealthBlock-AppointAI.git
cd HealthBlock-AppointAI
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and configure your MySQL credentials, SMTP credentials and Flask secret key.

Never commit your `.env` file.

### 5. Configure MySQL

Execute the database schema provided in `healt database.txt` using MySQL Workbench.

### 6. Run the application

```bash
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## 📧 Email Notifications

HealthBlock supports appointment confirmation emails and vaccination reminder confirmation emails.

For scheduled due-date notifications, configure `send_due_vaccination_reminders.py` to execute daily using a task scheduler.

## 🧪 Testing and Security Assessment

- User authentication testing
- Appointment booking testing
- Email notification testing
- Vaccination reminder testing
- Dependency vulnerability scanning using pip-audit
- Python static security analysis using Bandit

## 🌐 Live Demo

Deployment planned.

## 🔮 Future Enhancements

- Role-based access for doctors and administrators
- Improved concurrent appointment token generation
- Persistent distributed rate limiting
- Multilingual accessibility
- Advanced appointment analytics
- Cloud-based notification scheduling

## ⚠️ Disclaimer

HealthBlock is an academic healthcare prototype intended for educational and demonstration purposes. It is not a certified clinical system or a substitute for professional medical advice. Demonstration doctor and PHC information must not be treated as verified healthcare information.

## 👩‍💻 Developer

**Sambangi Asha Jyothi**

B.Tech – Artificial Intelligence and Data Science

GitHub: https://github.com/Sambangi-Asha

---

⭐ If you find this project useful, consider starring the repository.
- This is an academic demo project, not a production-ready medical records system. Password hashing, CSRF protection and authentication rate limiting are implemented. Production deployment requires additional access controls, persistent rate limiting, privacy safeguards and stronger appointment concurrency controls.