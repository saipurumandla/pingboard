from werkzeug.middleware.proxy_fix import ProxyFix

from pingboard import start

app = start()

if __name__ == '__main__':
    app.run()
else:
    # only for use behind nginx, see docs/nginx.conf
    app.wsgi_app = ProxyFix(app.wsgi_app)
