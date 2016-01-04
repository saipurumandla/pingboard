from werkzeug.contrib.fixers import ProxyFix

from web import app, start

start()
# only for use behind nginx, see docs/nginx.conf
app.wsgi_app = ProxyFix(app.wsgi_app)
