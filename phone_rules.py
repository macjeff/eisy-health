"""Which node values send a phone or Alexa alert."""
TITLE = 'EISY Health'
QUIET = ('reboot', 'updates')
TEXT = {'problem': 'GV11'}
# (nodedef, driver, label, bad values or 'count' or 'new', words, good values)
RULES = [
    ('controller', 'GV10', 'problem', {1}, {1: 'found', 0: 'cleared'}, (0,)),
    ('controller', 'GV1', 'reboot', {1}, {1: 'the eisy just rebooted'}, (0,)),
    ('ehsystem', 'ST', 'updates', {1}, {1: 'are waiting'}, (0,)),
]
