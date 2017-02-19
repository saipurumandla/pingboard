import smtplib
import socket
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formatdate

from pingboard.alerts.error import AlertError


def send(conf, subject, body):
    msg = MIMEText(body.encode('utf-8'), 'plain', 'utf-8')
    msg['Subject'] = Header(' '.join(subject.split()), 'utf-8')
    msg['From'] = conf['from']
    msg['To'] = ', '.join(conf['to'])
    msg['Date'] = formatdate(localtime=True)

    try:
        send_message(conf, msg.as_string())
    except (smtplib.SMTPException, socket.error) as e:
        raise AlertError(e)


def send_message(conf, text):
    server = smtplib.SMTP(conf.get('host', 'localhost'), conf.get('port', 25),
                          timeout=20)
    try:
        if conf.get('tls'):
            server.starttls()
        if conf.get('user'):
            server.login(conf['user'], conf['password'])
        server.sendmail(conf['from'], conf['to'], text)
    finally:
        server.close()
