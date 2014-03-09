import requests


def check(url):
    try:
        r = requests.get(url)
    except requests.RequestException as e:
        return False, e.__class__.__name__
    return r.status_code == 200, str(r.status_code)
