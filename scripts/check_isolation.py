"""Every check script runs in its own Compose project and ports, so it can never touch the demo you are running."""

CHECK_ENV = {"COMPOSE_PROJECT_NAME": "sensorguard-check", "DASHBOARD_PORT": "8091", "ATTACKER_PORT": "8093"}
CHECK_URL = "http://127.0.0.1:8091"
CHECK_ATTACKER_URL = "http://127.0.0.1:8093"
