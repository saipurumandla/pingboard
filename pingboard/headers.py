from flask import current_app, request

POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; "
          "img-src 'self'; form-action 'self'; frame-ancestors 'none'; "
          "base-uri 'none'")


def add_headers(response):
    headers = response.headers
    headers['Content-Security-Policy'] = POLICY
    headers['X-Content-Type-Options'] = 'nosniff'
    headers['X-Frame-Options'] = 'DENY'
    headers['Referrer-Policy'] = 'same-origin'
    if current_app.config['SESSION_COOKIE_SECURE']:
        headers['Strict-Transport-Security'] = 'max-age=31536000'
    if request.endpoint != 'static':
        # admin pages must not stay in the browser after log out
        headers.setdefault('Cache-Control', 'no-store')
    return response
