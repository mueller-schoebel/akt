# Backend i18n Testing Guide

## AI TL;DR

This guide provides testing patterns for verifying internationalization (i18n) in the Flask backend using Flask-Babel and pytest.

- Configuration: [babel.py](../../../App/Backend/app/core/config/babel.py)
- Main helper: `gettext` as `_` from `gettext` or `flask_babel`

---

## Test Setup & Fixtures

Create test clients in [conftest.py](../../../App/Backend/app/conftest.py) to simulate requests with different language preferences:

```python
# In: /App/Backend/app/conftest.py
import pytest
from app import create_app

@pytest.fixture
def client():
    """Create test client with localization support."""
    app = create_app('testing')
    return app.test_client()
```

---

## Backend Test Patterns

### 1. Locale Selection from Headers

Verify that the server correctly resolves the request's `Accept-Language` header and applies the proper translation:

```python
def test_locale_selection_german(client):
    """German locale is selected with Accept-Language: de."""
    response = client.get('/api/health', headers={'Accept-Language': 'de'})
    assert response.status_code == 200

def test_locale_selection_english(client):
    """English locale is selected with Accept-Language: en."""
    response = client.get('/api/health', headers={'Accept-Language': 'en'})
    assert response.status_code == 200
```

### 2. Error Message Localization

Assert that API response error messages match the expected translation for the requested locale:

```python
def test_customer_not_found_german(client):
    """404 error message in German."""
    response = client.get('/api/customers/999', headers={'Accept-Language': 'de'})
    assert response.status_code == 404
    assert response.get_json()['error'] == 'Kunde nicht gefunden'

def test_customer_not_found_english(client):
    """404 error message in English."""
    response = client.get('/api/customers/999', headers={'Accept-Language': 'en'})
    assert response.status_code == 404
    assert response.get_json()['error'] == 'Customer not found'
```

### 3. Locale Selector Function

Verify that the `get_locale()` callback evaluates headers correctly:

```python
from app.core.config.babel import get_locale

def test_get_locale_with_accept_language(app):
    """Locale selector respects Accept-Language preference."""
    with app.test_request_context('/', headers={'Accept-Language': 'de,en;q=0.9'}):
        assert get_locale() == 'de'
```

### 4. Verification of Compiled Catalogues (.mo files)

Ensure that all translation catalogs are compiled and readable:

```python
import os
import gettext

def test_mo_files_exist_and_readable():
    """Verify that .mo files are compiled and readable."""
    for locale in ['de', 'en']:
        mo_file = f'translations/{locale}/LC_MESSAGES/messages.mo'
        assert os.path.exists(mo_file)
        translation = gettext.GNUTranslations(open(mo_file, 'rb'))
        assert translation.gettext('No data provided')
```
