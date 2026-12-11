"""_send_email falls back to Resend when SendGrid refuses the request.

Pure unit tests: requests.post is faked, so nothing is sent and the
database is never touched.
"""
import pytest
import requests

import app as app_module
from config import Config


class _Resp:
    def __init__(self, ok):
        self.ok = ok

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError('401 Unauthorized')


@pytest.fixture(autouse=True)
def providers(monkeypatch):
    monkeypatch.setattr(Config, 'SENDGRID_API_KEY', 'sg-key')
    monkeypatch.setattr(Config, 'SENDGRID_FROM', 'x@example.com')
    monkeypatch.setattr(Config, 'RESEND_API_KEY', 'resend-key')


def test_sendgrid_success_does_not_touch_resend(monkeypatch):
    urls = []
    monkeypatch.setattr(app_module.requests, 'post', lambda url, **kw: urls.append(url) or _Resp(True))
    app_module._send_email('a@example.com', 'Hi', '<p>x</p>')
    assert urls == ['https://api.sendgrid.com/v3/mail/send']


def test_falls_back_to_resend_when_sendgrid_refuses(monkeypatch):
    urls = []
    monkeypatch.setattr(
        app_module.requests, 'post', lambda url, **kw: urls.append(url) or _Resp('sendgrid' not in url)
    )
    app_module._send_email('a@example.com', 'Hi', '<p>x</p>')
    assert urls == ['https://api.sendgrid.com/v3/mail/send', 'https://api.resend.com/emails']


def test_raises_when_every_provider_fails(monkeypatch):
    monkeypatch.setattr(app_module.requests, 'post', lambda url, **kw: _Resp(False))
    with pytest.raises(requests.HTTPError):
        app_module._send_email('a@example.com', 'Hi', '<p>x</p>')


def test_network_error_on_sendgrid_still_falls_back(monkeypatch):
    urls = []

    def fake_post(url, **kw):
        urls.append(url)
        if 'sendgrid' in url:
            raise requests.ConnectionError('down')
        return _Resp(True)

    monkeypatch.setattr(app_module.requests, 'post', fake_post)
    app_module._send_email('a@example.com', 'Hi', '<p>x</p>')
    assert urls[-1] == 'https://api.resend.com/emails'
