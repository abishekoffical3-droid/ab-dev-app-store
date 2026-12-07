from backend.app.config import settings

print('App:', settings.app_name)
print('Environment:', settings.app_env)
print('Owner email configured:', settings.owner_email)
print('Database URL configured:', bool(settings.database_url))
print('Google OAuth configured:', bool(settings.google_client_id and settings.google_client_secret))
print('SMTP configured:', bool(settings.smtp_host))