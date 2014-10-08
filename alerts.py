import smtplib
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formatdate


def send_mail(conf, subject, body):
    msg = MIMEText(body.encode('utf-8'), 'plain', 'utf-8')
    msg['Subject'] = Header(' '.join(subject.split()), 'utf-8')
    msg['From'] = conf['from']
    msg['To'] = ', '.join(conf['to'])
    msg['Date'] = formatdate(localtime=True)

    server = smtplib.SMTP(conf.get('host', 'localhost'), conf.get('port', 25),
                          timeout=20)
    try:
        if conf.get('tls'):
            server.starttls()
        if conf.get('user'):
            server.login(conf['user'], conf['password'])
        server.sendmail(conf['from'], conf['to'], msg.as_string())
    finally:
        server.close()


def site_down(conf, site, result, at):
    send_mail(conf, '%s is down' % site['name'],
              '%s\n%s\n\n%s, checked at %s UTC\n' % (
                  site['name'], site['url'], result['error'], at))


def site_up(conf, site, at):
    send_mail(conf, '%s is back' % site['name'],
              '%s\n%s\n\nok again, checked at %s UTC\n' % (
                  site['name'], site['url'], at))
