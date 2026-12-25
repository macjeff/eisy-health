"""Words shown in text boxes. The eisy screen only shows words that are in the
plugin's own list, so each new word is added to the list and the list is sent."""
import json
import os
import threading
import time

import udi_interface

LOGGER = udi_interface.LOGGER
LOCK = threading.RLock()
LIMIT = 2000
SETTLE = 5
# the screen puts a backslash before these, so use look-alike characters
LOOKALIKE = str.maketrans({'!': '\u01c3', '#': '\u266f', '=': '\uff1d', ':': '\u2236'})
HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = os.path.join(HERE, 'persist', 'words.json')
_sent = set()


def _load():
    try:
        with open(BOOK) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'next': 1, 'names': {'0': 'None'}}


def _tidy(text):
    # the eisy cuts long words and then its status list cannot be read by anything
    return str(text or '').translate(LOOKALIKE).encode('utf-8')[:240].decode('utf-8', 'ignore')


def _add(book, text):
    names = book['names']
    found = next((k for k, v in names.items() if v == text), None)
    if found is None:
        found = str(book['next'] if book['next'] <= LIMIT else 1)
        names[found] = text
        book['next'] = int(found) + 1
    return int(found)


def _register(poly, editor, texts):
    """Put words in the list, sending the list once if any of them is not there yet."""
    with LOCK:
        book = _load()
        numbers = [_add(book, t) for t in texts]
        names = book['names']
        if any(t not in _sent for t in texts):
            try:
                with open(BOOK, 'w') as f:
                    json.dump(book, f)
            except OSError as ex:
                LOGGER.warning('Word list not saved: %s', ex)
            try:
                with open(os.path.join(HERE, 'profile.json')) as f:
                    profile = json.load(f)
                for item in profile['editors']:
                    if item['id'] == editor:
                        item['ranges'][0]['names'] = names
                        item['ranges'][0]['subset'] = '0-%d' % max(int(k) for k in names)
                poly.updateJsonProfile(profile, {'waitResponse': False})
                _sent.clear()
                _sent.update(names.values())
                # the eisy shows a number if the word arrives before the new list loads
                time.sleep(SETTLE)
            except Exception as ex:
                LOGGER.warning('Word list not sent: %s', ex)
        return numbers


def prime(poly, editor, texts):
    """Add several words at once so there is only one wait."""
    texts = [t for t in (_tidy(x) for x in texts) if t]
    if texts:
        _register(poly, editor, texts)


def show(node, driver, editor, text):
    text = _tidy(text)
    if not text or text == 'None':
        node.setDriver(driver, 0, uom=25, text='None', force=True)
        return
    node.setDriver(driver, _register(node.poly, editor, [text])[0], uom=25, text=text, force=True)
