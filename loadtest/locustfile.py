"""Prueba de stress de la API de lista negra (Entrega 4 - Monitoreo continuo).

Mezcla trafico normal (lecturas y escrituras en PostgreSQL) con un porcentaje
pequeno de peticiones invalidas para que New Relic registre errores (401, 400, 409).

Ejemplo (sin interfaz, 5 minutos, hasta 100 usuarios):
    $env:AUTH_TOKEN = "<token de la API>"
    locust -f loadtest/locustfile.py --host http://<alb> --headless -u 100 -r 5 -t 5m --html reports/locust.html
"""
import os
import random
import uuid

from locust import HttpUser, between, task

AUTH_TOKEN = os.environ.get('AUTH_TOKEN', 'token-local-desarrollo')


class BlacklistUser(HttpUser):
    wait_time = between(0.5, 2)

    def on_start(self):
        self.headers = {'Authorization': f'Bearer {AUTH_TOKEN}'}
        self.emails = []

    def _add_email(self):
        email = f'stress-{uuid.uuid4().hex[:12]}@loadtest.com'
        body = {
            'email': email,
            'app_uuid': str(uuid.uuid4()),
            'blocked_reason': 'Prueba de stress',
        }
        with self.client.post('/blacklists', json=body, headers=self.headers,
                              name='POST /blacklists', catch_response=True) as response:
            if response.status_code == 201:
                self.emails.append(email)
                response.success()
            else:
                response.failure(f'Se esperaba 201 y llegó {response.status_code}')

    @task(2)
    def health(self):
        self.client.get('/', name='GET /')

    @task(3)
    def add_to_blacklist(self):
        self._add_email()

    @task(6)
    def check_blacklisted(self):
        if not self.emails:
            self._add_email()
            return
        email = random.choice(self.emails)
        self.client.get(f'/blacklists/{email}', headers=self.headers, name='GET /blacklists/[email]')

    @task(2)
    def check_not_blacklisted(self):
        email = f'libre-{uuid.uuid4().hex[:12]}@loadtest.com'
        self.client.get(f'/blacklists/{email}', headers=self.headers, name='GET /blacklists/[email]')

    # ---------- Errores esperados: Locust los cuenta como éxito, New Relic como error ----------

    def _expect(self, response, status):
        if response.status_code == status:
            response.success()
        else:
            response.failure(f'Se esperaba {status} y llegó {response.status_code}')

    @task(1)
    def without_token(self):
        with self.client.get('/blacklists/alguien@loadtest.com', name='[error] GET sin token 401',
                             catch_response=True) as response:
            self._expect(response, 401)

    @task(1)
    def invalid_body(self):
        body = {'email': 'no-es-un-email', 'app_uuid': 'no-es-uuid'}
        with self.client.post('/blacklists', json=body, headers=self.headers,
                              name='[error] POST inválido 400', catch_response=True) as response:
            self._expect(response, 400)

    @task(1)
    def duplicated(self):
        if not self.emails:
            return
        body = {'email': self.emails[0], 'app_uuid': str(uuid.uuid4())}
        with self.client.post('/blacklists', json=body, headers=self.headers,
                              name='[error] POST duplicado 409', catch_response=True) as response:
            self._expect(response, 409)
