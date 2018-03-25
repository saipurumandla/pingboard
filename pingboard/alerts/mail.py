import smtplib
import socket
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, parseaddr

from pingboard.alerts.error import AlertError


def send(conf, subject, body):
    msg = MIMEText(body.encode('utf-8'), 'plain', 'utf-8')
    msg['Subject'] = encode(' '.join(subject.split()))
    msg['From'] = address(conf['from'])
    msg['To'] = ', '.join(address(to) for to in conf['to'])
    msg['Date'] = formatdate(localtime=True)

    try:
        send_message(conf, msg.as_string())
    except (smtplib.SMTPException, socket.error) as e:
        raise AlertError(error_text(e))


def encode(text):
    # no charset: ascii stays readable, the rest is utf-8
    return Header(text, maxlinelen=66).encode()


def address(text):
    # only the name is encoded, mail servers can not read the address then
    name, addr = parseaddr(text)
    return formataddr((encode(name), addr)) if name else addr


def error_text(e):
    if isinstance(e, smtplib.SMTPResponseException):
        answer = e.smtp_error
        if isinstance(answer, bytes):
            answer = answer.decode('utf-8', 'replace')
        return u'%d %s' % (e.smtp_code, answer)
    return u'%s' % e


def send_message(conf, text):
    server = smtplib.SMTP(conf.get('host', 'localhost'), conf.get('port', 25),
                          timeout=20)
    try:
        if conf.get('tls'):
            server.starttls()
        if conf.get('user'):
            server.login(conf['user'], conf['password'])
        server.sendmail(parseaddr(conf['from'])[1],
                        [parseaddr(to)[1] for to in conf['to']], text)
    finally:
        server.close()
